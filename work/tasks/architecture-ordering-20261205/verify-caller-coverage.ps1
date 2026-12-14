[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'CALLER-COVERAGE.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$graph = Get-Content -LiteralPath (Join-Path $taskRoot 'DEPENDENCY-GRAPH.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$registryIds = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($module in @($registry.modules)) { [void]$registryIds.Add([string]$module.id) }
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
function Test-ContainedPath([string]$base, [string]$relative) {
    $basePrefix = ([System.IO.Path]::GetFullPath($base)).TrimEnd('\') + '\'
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $base ($relative -replace '/', '\')))
    return $candidate.StartsWith($basePrefix, [System.StringComparison]::OrdinalIgnoreCase)
}
if ($manifest.schema -ne 1) { $failures.Add("unsupported caller coverage schema: $($manifest.schema)") }
if ($manifest.globalAbsenceClaimed -ne $false) { $failures.Add('caller coverage must not claim global absence') }
if ([string]$manifest.executionState -ne 'not-executed') { $failures.Add("caller coverage executionState must remain not-executed: $($manifest.executionState)") }
if ([string]$manifest.registry -ne 'work/tasks/architecture-ordering-20261205/SOURCE-REGISTRY.json') { $failures.Add('caller coverage registry reference drifted') }
if ([string]$manifest.graph -ne 'work/tasks/architecture-ordering-20261205/DEPENDENCY-GRAPH.json') { $failures.Add('caller coverage graph reference drifted') }
$covered = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($entry in @($graph.callerEvidence)) {
    if ($entry.module) { [void]$covered.Add([string]$entry.module) }
    foreach ($module in @($entry.modules | Where-Object { $null -ne $_ })) { [void]$covered.Add([string]$module) }
}
$expected = @($registry.modules | Where-Object { -not $covered.Contains([string]$_.id) } | ForEach-Object { [string]$_.id } | Sort-Object)
$declared = @($manifest.uncovered | ForEach-Object { [string]$_.moduleId } | Sort-Object)
if (($expected -join '|') -cne ($declared -join '|')) { [void]$failures.Add('uncovered module set does not match graph callerEvidence complement') }
$allowed = @('external-interface-no-local-caller','static-module-evidence-only','policy-boundary-no-runtime-caller')
foreach ($entry in @($manifest.uncovered)) {
    if (-not $registryIds.Contains([string]$entry.moduleId)) { [void]$failures.Add("unknown uncovered module: $($entry.moduleId)") }
    if ($allowed -notcontains [string]$entry.status) { [void]$failures.Add("$($entry.moduleId): unknown status $($entry.status)") }
    foreach ($evidence in @($entry.evidence)) {
        $relativeEvidence = [string]$evidence
        if ($relativeEvidence -match $forbidden) { [void]$failures.Add("$($entry.moduleId): forbidden evidence $relativeEvidence"); continue }
        if (-not (Test-ContainedPath $workspace $relativeEvidence)) { [void]$failures.Add("$($entry.moduleId): evidence escapes workspace $relativeEvidence"); continue }
        $path = Join-Path $workspace ($relativeEvidence -replace '/', '\')
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("$($entry.moduleId): missing evidence $evidence") }
    }
}
if (@($declared | Group-Object | Where-Object Count -gt 1).Count -gt 0) { [void]$failures.Add('duplicate uncovered module record') }
if ($failures.Count -gt 0) { throw "caller coverage failed:`n$($failures -join "`n")" }
[pscustomobject]@{ Result='PASS'; RegistryModules=@($registry.modules).Count; CallerCovered=$covered.Count; ExplicitlyUncovered=$declared.Count; GlobalAbsenceClaimed=$false; Scope='callerEvidence complement only' }
