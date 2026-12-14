[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'WLAN-STATE-OWNERSHIP.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
$allowedStatuses = @('competing-declarative-variants','overlapping-installer-copies','multiple-runtime-writers','partial-cleanup','read-only-observer')
$moduleIds = @($registry.modules | ForEach-Object { [string]$_.id })
$allPaths = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)

if ($manifest.schema -ne 1) { throw "Unsupported WLAN state ownership schema: $($manifest.schema)" }
if ([string]$manifest.executionState -ne 'not-executed') { $failures.Add('executionState must remain not-executed') }
foreach ($moduleId in @($manifest.modules)) {
    if ($moduleIds -notcontains [string]$moduleId) { $failures.Add("unknown registry module: $moduleId") }
}
foreach ($state in @($manifest.states)) {
    if ($allowedStatuses -notcontains [string]$state.status) { $failures.Add("unknown state status $($state.status): $($state.id)") }
    if ($null -ne $state.owner) { $failures.Add("owner must remain unresolved: $($state.id)") }
    foreach ($relative in @($state.writers) + @($state.readers) + @($state.assertions | ForEach-Object { $_.path } | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) })) {
        if (-not [string]::IsNullOrWhiteSpace([string]$relative)) { [void]$allPaths.Add([string]$relative) }
    }
}
foreach ($group in @($manifest.equivalenceGroups)) { foreach ($relative in @($group)) { [void]$allPaths.Add([string]$relative) } }
foreach ($check in @($manifest.differentFrom)) {
    [void]$allPaths.Add([string]$check.base)
    foreach ($relative in @($check.variants)) { [void]$allPaths.Add([string]$relative) }
}
foreach ($relative in @($manifest.evidence)) { [void]$allPaths.Add([string]$relative) }

$hashes = @{}
foreach ($relative in $allPaths) {
    if ($relative -match $forbidden) { $failures.Add("forbidden path: $relative"); continue }
    $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing path: $relative"); continue }
    $hashes[$relative] = (Get-FileHash -LiteralPath $absolute -Algorithm SHA256).Hash
}

foreach ($group in @($manifest.equivalenceGroups)) {
    $groupHashes = @($group | ForEach-Object { $hashes[[string]$_] } | Where-Object { $_ })
    if ($groupHashes.Count -gt 0 -and @($groupHashes | Select-Object -Unique).Count -ne 1) { $failures.Add("equivalence drift: $($group -join ', ')") }
}
foreach ($check in @($manifest.differentFrom)) {
    $baseHash = $hashes[[string]$check.base]
    foreach ($variant in @($check.variants)) {
        if ($baseHash -and $hashes[[string]$variant] -and $baseHash -eq $hashes[[string]$variant]) { $failures.Add("unexpected equality: $($check.base) == $variant") }
    }
}
foreach ($state in @($manifest.states)) {
    foreach ($assertion in @($state.assertions)) {
        $absolute = Join-Path $workspaceRoot ([string]$assertion.path -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { continue }
        $content = Get-Content -LiteralPath $absolute -Raw
        if ($assertion.PSObject.Properties.Name -contains 'contains' -and -not $content.Contains([string]$assertion.contains)) { $failures.Add("missing assertion $($state.id): $($assertion.path) contains '$($assertion.contains)'") }
        if ($assertion.PSObject.Properties.Name -contains 'notContains' -and $content.Contains([string]$assertion.notContains)) { $failures.Add("negative assertion failed $($state.id): $($assertion.path) contains '$($assertion.notContains)'") }
    }
}
if ($failures.Count -gt 0) { throw "WLAN state ownership audit failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    States = @($manifest.states).Count
    TrackedPaths = $allPaths.Count
    EquivalenceGroups = @($manifest.equivalenceGroups).Count
    UnresolvedDecisions = @($manifest.unresolvedDecisions).Count
    ExecutionState = $manifest.executionState
    Scope = 'offline-static-state-ownership'
}
