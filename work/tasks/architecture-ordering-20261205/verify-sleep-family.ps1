[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifestPath = Join-Path $taskRoot 'SLEEP-FAMILY.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { [void]$problems.Add("unsupported schema: $($manifest.schema)") }
if ([string]$manifest.executionPolicy -ne 'not-executed') { [void]$problems.Add('execution policy must remain not-executed') }

$candidate = Join-Path $workspaceRoot ($manifest.sourceAuthority.candidate -replace '/', '\')
if (-not (Test-Path -LiteralPath $candidate -PathType Container)) { [void]$problems.Add("missing candidate source: $($manifest.sourceAuthority.candidate)") }

$observed = @()
foreach ($entry in @($manifest.observationAuthorities)) {
    $observed += [string]$entry.path
    $absolute = Join-Path $workspaceRoot ($entry.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Container)) { [void]$problems.Add("missing observation boundary: $($entry.path)") }
    if ([string]$entry.executionState -ne 'not-executed') { [void]$problems.Add("$($entry.path): execution must remain not-executed") }
}
$actualSleepDirs = @(Get-ChildItem -LiteralPath $workspaceRoot\work\dev -Directory | Where-Object { $_.Name -like 'sleep-*' } | ForEach-Object { 'work/dev/' + $_.Name } | Sort-Object)
if ((@($observed | Sort-Object) -join '|') -ne ($actualSleepDirs -join '|')) { [void]$problems.Add('sleep-* directory coverage drifted from manifest') }

$legacyCount = 0
foreach ($entry in @($manifest.legacyConsumers)) {
    $legacyCount++
    $absolute = Join-Path $workspaceRoot ($entry.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { [void]$problems.Add("missing legacy consumer: $($entry.path)") }
}

$left = Join-Path $workspaceRoot 'work\dev\aoss-stats\elishsleepst_system.cmd'
$right = Join-Path $workspaceRoot 'work\dev\pack1\elishsleepst_system.cmd'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $left).Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $right).Hash) {
    [void]$problems.Add('duplicated SYSTEM helper copies diverged')
}

if ($problems.Count -gt 0) { throw "sleep family boundary failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    CandidateSource = $manifest.sourceAuthority.candidate
    SleepDirectories = $actualSleepDirs.Count
    ObservationBoundaries = @($manifest.observationAuthorities).Count
    LegacyConsumers = $legacyCount
    HelperEquivalence = 'PASS'
    ExecutionPolicy = $manifest.executionPolicy
    Scope = $manifest.scope
}
