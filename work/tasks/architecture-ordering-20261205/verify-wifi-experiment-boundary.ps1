[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$root = Join-Path $workspaceRoot 'work\dev'
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'WIFI-EXPERIMENT-BOUNDARY.json') -Raw | ConvertFrom-Json
$allowedCategories = @('experiment', 'evidence', 'artifact')
$allowedStates = @('registry-referenced', 'diagnostic-evidence', 'device-scope-excluded', 'uefi-artifact-evidence')
$problems = [System.Collections.Generic.List[string]]::new()
$actual = @(Get-ChildItem -LiteralPath $root -Directory | Where-Object { $_.Name -like 'wifi-*' } | ForEach-Object { $_.Name } | Sort-Object)
$declared = @($manifest.entries | ForEach-Object { [string]$_.path } | Sort-Object)

foreach ($name in $actual) { if (@($declared | Where-Object { $_ -eq $name }).Count -ne 1) { [void]$problems.Add("work/dev/${name}: missing or duplicated manifest entry") } }
foreach ($name in $declared) { if (@($actual | Where-Object { $_ -eq $name }).Count -ne 1) { [void]$problems.Add("manifest entry is not a current wifi child: $name") } }
foreach ($entry in @($manifest.entries)) {
    if ($allowedCategories -notcontains [string]$entry.category) { [void]$problems.Add("$($entry.path): unknown category") }
    if ($allowedStates -notcontains [string]$entry.state) { [void]$problems.Add("$($entry.path): unknown state") }
    if ([string]$entry.executionState -ne 'not-executed') { [void]$problems.Add("$($entry.path): execution must remain not-executed") }
}
if ($problems.Count -gt 0) { throw "wifi experiment boundary failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Root = 'work/dev'
    WifiDirectories = $actual.Count
    ManifestEntries = $declared.Count
    DeviceOrUefiExcluded = @($manifest.entries | Where-Object { $_.state -in @('device-scope-excluded', 'uefi-artifact-evidence') }).Count
    ExecutionPolicy = 'not-executed'
    Scope = $manifest.scope
}
