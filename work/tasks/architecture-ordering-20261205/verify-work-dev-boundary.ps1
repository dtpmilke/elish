[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$root = Join-Path $workspaceRoot 'work\dev'
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'WORK-DEV-BOUNDARY.json') -Raw | ConvertFrom-Json
$allowedCategories = @('experiment', 'protected')
$allowedStates = @('patch-chain-covered', 'registry-referenced', 'protected-excluded', 'inventory-only')
$problems = [System.Collections.Generic.List[string]]::new()
$actual = @(Get-ChildItem -LiteralPath $root -Directory | ForEach-Object { $_.Name } | Sort-Object)
$declared = @($manifest.groups | ForEach-Object { $_.paths } | ForEach-Object { [string]$_ } | Sort-Object)

foreach ($name in $actual) {
    if (@($declared | Where-Object { $_ -eq $name }).Count -ne 1) {
        [void]$problems.Add("work/dev/${name}: missing or duplicated manifest entry")
    }
}
foreach ($name in $declared) {
    if (@($actual | Where-Object { $_ -eq $name }).Count -ne 1) {
        [void]$problems.Add("manifest entry is not a current work/dev child: $name")
    }
}
foreach ($group in @($manifest.groups)) {
    if ([string]::IsNullOrWhiteSpace([string]$group.name)) {
        [void]$problems.Add('group missing name')
    }
    if ($allowedCategories -notcontains [string]$group.category) {
        [void]$problems.Add("$($group.name): unknown category $($group.category)")
    }
    if ($allowedStates -notcontains [string]$group.state) {
        [void]$problems.Add("$($group.name): unknown state $($group.state)")
    }
    if (@($group.paths).Count -eq 0) {
        [void]$problems.Add("$($group.name): empty path group")
    }
}
$signed = @($manifest.groups | Where-Object { $_.state -eq 'protected-excluded' } | ForEach-Object { $_.paths })
if ($signed.Count -ne 1 -or $signed[0] -ne 'signed') {
    [void]$problems.Add('protected-excluded scope must contain exactly work/dev/signed')
}

if ($problems.Count -gt 0) { throw "work/dev boundary coverage failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Root = 'work/dev'
    TopLevelDirectories = $actual.Count
    ManifestEntries = $declared.Count
    Groups = @($manifest.groups).Count
    Scope = $manifest.scope
}
