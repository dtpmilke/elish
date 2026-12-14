[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'WIN-STAGING-AUDIT.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
function Resolve-WorkspacePath([string]$relative) { Join-Path $workspace ($relative -replace '/', '\') }

if ([int]$manifest.schema -ne 1 -or [string]$manifest.executionState -ne 'not-executed') { [void]$failures.Add('manifest policy state drift') }
$root = Resolve-WorkspacePath ([string]$manifest.root)
$actual = @(Get-ChildItem -LiteralPath $root -File -Recurse | ForEach-Object { $_.FullName.Substring($root.Length + 1).Replace('\','/') } | Sort-Object)
$matches = @{}
foreach ($group in @($manifest.groups)) {
    foreach ($prefix in @($group.prefixes | Where-Object { $null -ne $_ })) {
        $prefixText = [string]$prefix
        foreach ($relative in @($actual | Where-Object { $_.StartsWith($prefixText, [System.StringComparison]::OrdinalIgnoreCase) })) {
            if ($matches.ContainsKey($relative)) { [void]$failures.Add("overlapping groups for $relative") } else { $matches[$relative] = [string]$group.id }
        }
    }
    foreach ($relative in @($group.rootFiles | Where-Object { $null -ne $_ })) {
        if ($actual -notcontains [string]$relative) { [void]$failures.Add("$($group.id): missing root file $relative") }
        elseif ($matches.ContainsKey([string]$relative)) { [void]$failures.Add("overlapping root file $relative") }
        else { $matches[[string]$relative] = [string]$group.id }
    }
    foreach ($moduleId in @($group.moduleIds | Where-Object { $null -ne $_ })) {
        if (@($registry.modules | Where-Object { [string]$_.id -eq [string]$moduleId }).Count -ne 1) { [void]$failures.Add("$($group.id): unknown module $moduleId") }
    }
}
foreach ($relative in $actual) { if (-not $matches.ContainsKey($relative)) { [void]$failures.Add("unclassified data/share/win file $relative") } }
$boundary = @($registry.modules | Where-Object { $_.id -eq 'data-share-boundary' }) | Select-Object -First 1
if ($null -eq $boundary) { [void]$failures.Add('data-share-boundary module missing') }
else {
    $paths = @($boundary.paths | ForEach-Object { [string]$_.path })
    foreach ($required in @('data/share/win','work/tasks/architecture-ordering-20261205/WIN-STAGING-AUDIT.json','work/tasks/architecture-ordering-20261205/verify-win-staging-audit.ps1')) { if ($paths -notcontains $required) { [void]$failures.Add("registry missing $required") } }
}
if ($failures.Count -gt 0) { throw "Windows staging audit failed:`n$($failures -join "`n")" }
[pscustomobject]@{ Result='PASS'; Files=$actual.Count; Groups=@($manifest.groups).Count; Unclassified=0; ExecutionState=[string]$manifest.executionState; DeviceAction='not-executed' }
