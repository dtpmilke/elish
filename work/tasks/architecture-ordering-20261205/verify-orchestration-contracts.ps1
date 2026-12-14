[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ORCHESTRATION-CONTRACTS.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowedStatuses = @('documented','unresolved')
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
$moduleIds = @($registry.modules | ForEach-Object { [string]$_.id })

if ($manifest.schema -ne 1) { throw "Unsupported orchestration contract schema: $($manifest.schema)" }
if ([string]$manifest.executionState -ne 'not-executed') { $failures.Add('executionState must remain not-executed') }
foreach ($moduleId in @($manifest.modules)) { if ($moduleIds -notcontains [string]$moduleId) { $failures.Add("unknown module: $moduleId") } }
foreach ($contract in @($manifest.contracts)) {
    if ($allowedStatuses -notcontains [string]$contract.status) { $failures.Add("unknown status: $($contract.status)") }
    if ($moduleIds -notcontains [string]$contract.from) { $failures.Add("unknown from module: $($contract.from)") }
    if ($moduleIds -notcontains [string]$contract.to) { $failures.Add("unknown to module: $($contract.to)") }
    foreach ($relative in @($contract.evidence) + @($contract.assertions | ForEach-Object { $_.path })) {
        if ([string]::IsNullOrWhiteSpace([string]$relative)) { continue }
        if ([string]$relative -match $forbidden) { $failures.Add("forbidden evidence: $relative"); continue }
        $absolute = Join-Path $workspaceRoot ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing evidence: $relative") }
    }
    foreach ($assertion in @($contract.assertions)) {
        $absolute = Join-Path $workspaceRoot ([string]$assertion.path -replace '/', '\')
        if (Test-Path -LiteralPath $absolute -PathType Leaf) {
            $content = Get-Content -LiteralPath $absolute -Raw
            if (-not $content.Contains([string]$assertion.contains)) { $failures.Add("assertion failed: $($contract.from) -> $($contract.to): $($assertion.path)") }
        }
    }
}
if (@($manifest.contracts | ForEach-Object { "$($_.kind)|$($_.from)|$($_.to)" } | Group-Object | Where-Object Count -gt 1).Count -gt 0) { $failures.Add('duplicate orchestration contract') }
if ($failures.Count -gt 0) { throw "orchestration contract audit failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Contracts = @($manifest.contracts).Count
    Modules = @($manifest.modules).Count
    Unresolved = @($manifest.contracts | Where-Object status -eq 'unresolved').Count
    ExecutionState = $manifest.executionState
    Scope = 'offline-static-orchestration'
}
