[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$root = Join-Path $workspaceRoot 'data\xe'
$manifestPath = Join-Path $taskRoot 'DATA-XE-BOUNDARY.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$allowedCategories = @(
    'subsystem-source', 'evidence-vendor-dump', 'evidence-tool', 'boot-artifact',
    'patcher-source', 'experiment-source', 'vendor-firmware', 'patched-artifact',
    'host-tool', 'experiment-artifact', 'release-artifact', 'external-shadow',
    'device-tool', 'tool', 'evidence-experiment', 'nested-source-tree'
)
$problems = [System.Collections.Generic.List[string]]::new()
$actual = @(Get-ChildItem -LiteralPath $root -Directory | ForEach-Object { $_.Name })
$declared = @($manifest.entries | ForEach-Object { [string]$_.path })

foreach ($name in $actual) {
    if (@($declared | Where-Object { $_ -eq $name }).Count -ne 1) {
        $problems.Add("data/xe/${name}: missing or duplicated manifest entry")
    }
}
foreach ($name in $declared) {
    if (@($actual | Where-Object { $_ -eq $name }).Count -ne 1) {
        $problems.Add("manifest entry is not a current data/xe child: $name")
    }
}
foreach ($entry in @($manifest.entries)) {
    if ($allowedCategories -notcontains [string]$entry.category) {
        $problems.Add("$($entry.path): unknown category $($entry.category)")
    }
    if ([string]::IsNullOrWhiteSpace([string]$entry.state)) {
        $problems.Add("$($entry.path): missing state")
    }
}

if ($problems.Count -gt 0) {
    throw "data/xe boundary coverage failed:`n$($problems -join "`n")"
}

[pscustomobject]@{
    Result = 'PASS'
    Root = 'data/xe'
    TopLevelDirectories = $actual.Count
    ManifestEntries = $declared.Count
    Scope = 'immediate-child-coverage-only'
}
