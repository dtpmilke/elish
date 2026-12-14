[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifestPath = Join-Path $taskRoot 'AUXILIARY-SUBSYSTEMS.json'
$registryPath = Join-Path $taskRoot 'SOURCE-REGISTRY.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json
$missing = [System.Collections.Generic.List[string]]::new()
$mismatches = [System.Collections.Generic.List[string]]::new()
$unexpectedEqual = [System.Collections.Generic.List[string]]::new()
$filesChecked = 0
$equivalenceGroups = 0
$separationChecks = 0
$stateContracts = 0
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
$moduleIds = @{}
foreach ($module in @($registry.modules)) { $moduleIds[[string]$module.id] = $true }

$allPaths = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($module in @($manifest.modules)) {
    foreach ($relative in @($module.files)) { [void]$allPaths.Add([string]$relative) }
    foreach ($group in @($module.equivalenceGroups)) {
        foreach ($relative in @($group)) { [void]$allPaths.Add([string]$relative) }
    }
    if ($null -ne $module.differentFrom) {
        foreach ($check in @($module.differentFrom)) {
            [void]$allPaths.Add([string]$check.base)
            foreach ($relative in @($check.variants)) { [void]$allPaths.Add([string]$relative) }
        }
    }
}

$hashes = @{}
foreach ($relative in $allPaths) {
    $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) {
        [void]$missing.Add($relative)
        continue
    }
    $filesChecked++
    $hashes[$relative] = (Get-FileHash -LiteralPath $absolute -Algorithm SHA256).Hash
}

foreach ($module in @($manifest.modules)) {
    foreach ($group in @($module.equivalenceGroups)) {
        $equivalenceGroups++
        $groupHashes = @($group | ForEach-Object { $hashes[[string]$_] } | Where-Object { $_ })
        if ($groupHashes.Count -gt 0 -and @($groupHashes | Select-Object -Unique).Count -ne 1) {
            [void]$mismatches.Add("$($module.id): equivalence group drift: $($group -join ', ')")
        }
    }
    if ($null -ne $module.differentFrom) {
        foreach ($check in @($module.differentFrom)) {
            $separationChecks++
            $baseHash = $hashes[[string]$check.base]
            foreach ($variant in @($check.variants)) {
                $variantHash = $hashes[[string]$variant]
                if ($baseHash -and $variantHash -and $baseHash -eq $variantHash) {
                    [void]$unexpectedEqual.Add("$($module.id): variant equals base: $($variant)")
                }
            }
        }
    }
}

if ($missing.Count -gt 0) { throw "Auxiliary manifest has missing files:`n$($missing -join "`n")" }
if ($mismatches.Count -gt 0) { throw "Auxiliary equivalence checks failed:`n$($mismatches -join "`n")" }
if ($unexpectedEqual.Count -gt 0) { throw "Auxiliary separation checks failed:`n$($unexpectedEqual -join "`n")" }

foreach ($contract in @($manifest.stateContracts)) {
    $stateContracts++
    if ([string]::IsNullOrWhiteSpace([string]$contract.id)) { throw 'Auxiliary state contract missing id' }
    if ([string]::IsNullOrWhiteSpace([string]$contract.resource)) { throw "Auxiliary state contract missing resource: $($contract.id)" }
    if ([string]$contract.status -ne 'unresolved') { throw "Auxiliary state contract must remain unresolved: $($contract.id)" }
    if ([string]$contract.executionState -ne 'not-executed') { throw "Auxiliary state contract must remain not-executed: $($contract.id)" }
    if ($null -ne $contract.owner) { throw "Auxiliary state contract owner must remain null: $($contract.id)" }
    if (@($contract.participants).Count -lt 2) { throw "Auxiliary state contract needs at least two participants: $($contract.id)" }
    foreach ($participant in @($contract.participants)) {
        if (-not $moduleIds.ContainsKey([string]$participant)) { throw "Unknown state contract participant: $participant" }
    }
    foreach ($evidence in @($contract.evidence)) {
        $relative = [string]$evidence.path
        if ([string]::IsNullOrWhiteSpace($relative) -or $relative -match $forbidden) { throw "Invalid state contract evidence: $relative" }
        $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { throw "Missing state contract evidence: $relative" }
        $text = Get-Content -LiteralPath $absolute -Raw
        foreach ($requiredText in @($evidence.requiredText)) {
            if (-not $text.Contains([string]$requiredText)) { throw "Missing state contract text '$requiredText' in $relative" }
        }
    }
}

[pscustomobject]@{
    Result = 'PASS'
    Modules = @($manifest.modules).Count
    FilesChecked = $filesChecked
    EquivalenceGroups = $equivalenceGroups
    SeparationChecks = $separationChecks
    StateContracts = $stateContracts
    StateOwnership = if ($stateContracts -gt 0) { 'explicitly unresolved' } else { 'not-declared' }
    Scope = 'offline-hashes-only'
}
