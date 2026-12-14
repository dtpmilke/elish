[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'HISTORICAL-TREES.json') -Raw | ConvertFrom-Json
$missing = [System.Collections.Generic.List[string]]::new()
$mismatches = [System.Collections.Generic.List[string]]::new()
$unexpectedEqual = [System.Collections.Generic.List[string]]::new()
$filesChecked = 0
$equivalenceGroups = 0
$separationChecks = 0
$requiredDeletionProofs = @('replacement', 'caller-absence', 'provenance', 'authorization')
$deletionGate = $manifest.deletionGate
if ([string]$deletionGate.currentAction -ne 'none') { [void]$mismatches.Add('deletion gate currentAction must remain none') }
if ([string]$deletionGate.manualReview -ne 'required') { [void]$mismatches.Add('deletion gate manualReview must remain required') }
if ($deletionGate.recoverableMoveAllowed -ne $false) { [void]$mismatches.Add('recoverable move must remain disallowed') }
$declaredDeletionProofs = @($deletionGate.requiredProofs | ForEach-Object { [string]$_ } | Sort-Object)
$expectedDeletionProofs = @($requiredDeletionProofs | Sort-Object)
if (($expectedDeletionProofs -join '|') -cne ($declaredDeletionProofs -join '|')) { [void]$mismatches.Add('deletion gate proof set drifted') }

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
                    [void]$unexpectedEqual.Add("$($module.id): variant equals base: $variant")
                }
            }
        }
    }
}

if ($missing.Count -gt 0) { throw "Historical manifest has missing files:`n$($missing -join "`n")" }
if ($mismatches.Count -gt 0) { throw "Historical equivalence checks failed:`n$($mismatches -join "`n")" }
if ($unexpectedEqual.Count -gt 0) { throw "Historical separation checks failed:`n$($unexpectedEqual -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Modules = @($manifest.modules).Count
    FilesChecked = $filesChecked
    EquivalenceGroups = $equivalenceGroups
    SeparationChecks = $separationChecks
    DeletionAction = $deletionGate.currentAction
    RequiredDeletionProofs = $declaredDeletionProofs.Count
    RecoverableMoveAllowed = $deletionGate.recoverableMoveAllowed
    Scope = 'offline-hashes-only'
}
