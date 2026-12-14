[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$root = Join-Path $workspaceRoot 'data\share'
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'DATA-SHARE-BOUNDARY.json') -Raw | ConvertFrom-Json
$allowedCategories = @('source', 'vendor', 'package', 'artifact', 'tool')
$problems = [System.Collections.Generic.List[string]]::new()
$actual = @(Get-ChildItem -LiteralPath $root -Directory | ForEach-Object { $_.Name })
$declared = @($manifest.entries | ForEach-Object { [string]$_.path })

foreach ($name in $actual) {
    if (@($declared | Where-Object { $_ -eq $name }).Count -ne 1) {
        [void]$problems.Add("data/share/${name}: missing or duplicated manifest entry")
    }
}
foreach ($name in $declared) {
    if (@($actual | Where-Object { $_ -eq $name }).Count -ne 1) {
        [void]$problems.Add("manifest entry is not a current data/share child: $name")
    }
}
foreach ($entry in @($manifest.entries)) {
    if ($allowedCategories -notcontains [string]$entry.category) {
        [void]$problems.Add("$($entry.path): unknown category $($entry.category)")
    }
    if ([string]::IsNullOrWhiteSpace([string]$entry.state)) {
        [void]$problems.Add("$($entry.path): missing state")
    }
}

if ($problems.Count -gt 0) { throw "data/share boundary coverage failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Root = 'data/share'
    TopLevelDirectories = $actual.Count
    ManifestEntries = $declared.Count
    Scope = 'immediate-child-coverage-only'
}
