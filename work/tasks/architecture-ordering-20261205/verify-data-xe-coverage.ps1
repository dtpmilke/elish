[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'DATA-XE-COVERAGE.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$root = Join-Path $workspace 'data\xe'
$actual = @(Get-ChildItem -LiteralPath $root -Directory | ForEach-Object { $_.Name } | Sort-Object)
$declared = @($manifest.entries | ForEach-Object { [string]$_.path } | Sort-Object)
if (($actual -join '|') -cne ($declared -join '|')) { [void]$failures.Add('data/xe entry set drift') }
$known = @($registry.modules | ForEach-Object { [string]$_.id })
foreach ($entry in @($manifest.entries)) {
    if ([string]::IsNullOrWhiteSpace([string]$entry.resolution)) { [void]$failures.Add("$($entry.path): missing resolution") }
    $moduleIds = @($entry.moduleIds | Where-Object { $null -ne $_ })
    if ($moduleIds.Count -eq 0) { [void]$failures.Add("$($entry.path): no boundary owner") }
    foreach ($moduleId in $moduleIds) { if ($known -notcontains [string]$moduleId) { [void]$failures.Add("$($entry.path): unknown module $moduleId") } }
    $absolute = Join-Path $root ([string]$entry.path)
    if (-not (Test-Path -LiteralPath $absolute -PathType Container)) { [void]$failures.Add("missing data/xe path $($entry.path)") }
}
$boundary = @($registry.modules | Where-Object { $_.id -eq 'data-xe-boundary' }) | Select-Object -First 1
if ($null -eq $boundary) { [void]$failures.Add('data-xe-boundary module missing') }
else {
    $paths = @($boundary.paths | ForEach-Object { [string]$_.path })
    foreach ($required in @('work/tasks/architecture-ordering-20261205/DATA-XE-COVERAGE.json','work/tasks/architecture-ordering-20261205/verify-data-xe-coverage.ps1')) { if ($paths -notcontains $required) { [void]$failures.Add("registry missing $required") } }
}
if ($failures.Count -gt 0) { throw "data/xe coverage failed:`n$($failures -join "`n")" }
[pscustomobject]@{ Result='PASS'; TopLevelDirectories=$actual.Count; Entries=$declared.Count; EntriesWithOwner=@($manifest.entries | Where-Object { @($_.moduleIds).Count -gt 0 }).Count; CanonicalClaims=0; Scope='top-level responsibility overlay' }
