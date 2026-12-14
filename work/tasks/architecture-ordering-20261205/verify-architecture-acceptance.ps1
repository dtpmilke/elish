[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ARCHITECTURE-ACCEPTANCE.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\/])(secrets|backup|work[\/]runs|work[\/]dev[\/]signed)([\/]|$)'
$expectedIds = @('single-source-of-truth','canonical-implementation','deep-modules','cohesion-and-coupling','change-locality','deletion-over-accumulation','machine-enforced-architecture','complete-architecture-map','preserve-functions-and-contracts','decisions-and-deviations')
$allowedStatuses = @('complete','improved','partial','not-proven')
$expectedLayerIds = @('ui-components','business-logic-domain','api-data-contracts','state-flow','data-cache','configuration-environment','errors-retries','logging-observability','access-authentication','naming-module-boundaries','utilities-infrastructure','tests-build-toolchain')
$allowedLayerStatuses = @('partial','improved','evidence-only','not-observed')

function Test-ContainedPath([string]$base, [string]$relative) {
    $basePrefix = ([System.IO.Path]::GetFullPath($base)).TrimEnd('\') + '\'
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $base ($relative -replace '/', '\')))
    return $candidate.StartsWith($basePrefix, [System.StringComparison]::OrdinalIgnoreCase)
}

if ($manifest.schema -ne 1) { [void]$failures.Add("unsupported acceptance schema: $($manifest.schema)") }
if ([string]$manifest.executionState -ne 'not-executed') { [void]$failures.Add('acceptance executionState must remain not-executed') }
if ($manifest.completionClaimed -ne $false) { [void]$failures.Add('acceptance matrix must not claim completion') }

$criteria = @($manifest.criteria)
$ids = @($criteria | ForEach-Object { [string]$_.id })
if (($ids | Sort-Object -Unique).Count -ne $ids.Count) { [void]$failures.Add('acceptance criteria IDs must be unique') }
$expectedKey = (($expectedIds | Sort-Object) -join '|')
$actualKey = (($ids | Sort-Object) -join '|')
if ($expectedKey -cne $actualKey) { [void]$failures.Add('acceptance criteria IDs do not match the objective matrix') }

$evidenceChecks = 0
 $layers = @($manifest.scopeLayers)
$layerIds = @($layers | ForEach-Object { [string]$_.id })
$expectedLayerKey = (($expectedLayerIds | Sort-Object) -join '|')
$actualLayerKey = (($layerIds | Sort-Object) -join '|')
if ($expectedLayerKey -cne $actualLayerKey) { [void]$failures.Add('scope layer IDs do not match the objective layer list') }
foreach ($layer in $layers) {
    $layerId = [string]$layer.id
    if ($allowedLayerStatuses -notcontains [string]$layer.status) { [void]$failures.Add("${layerId}: unsupported scope status $($layer.status)") }
    if ([string]::IsNullOrWhiteSpace([string]$layer.scopeNote)) { [void]$failures.Add("${layerId}: scopeNote is empty") }
    if ([string]::IsNullOrWhiteSpace([string]$layer.safeNextStep)) { [void]$failures.Add("${layerId}: safeNextStep is empty") }
    $evidence = @($layer.evidence)
    if ($evidence.Count -eq 0) { [void]$failures.Add("${layerId}: evidence is empty"); continue }
    foreach ($relative in $evidence) {
        $pathText = [string]$relative
        $evidenceChecks++
        if ($pathText -match $forbidden) { [void]$failures.Add("${layerId}: forbidden evidence path $pathText"); continue }
        if (-not (Test-ContainedPath $workspace $pathText)) { [void]$failures.Add("${layerId}: evidence escapes workspace $pathText"); continue }
        $path = Join-Path $workspace ($pathText -replace '/', '\')
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("${layerId}: missing evidence $pathText") }
    }
}
foreach ($criterion in $criteria) {
    $id = [string]$criterion.id
    if ($allowedStatuses -notcontains [string]$criterion.status) { [void]$failures.Add("${id}: unsupported status $($criterion.status)") }
    if ([string]::IsNullOrWhiteSpace([string]$criterion.blockerQuestion)) { [void]$failures.Add("${id}: blockerQuestion is empty") }
    if ([string]::IsNullOrWhiteSpace([string]$criterion.safeNextStep)) { [void]$failures.Add("${id}: safeNextStep is empty") }
    $evidence = @($criterion.evidence)
    if ($evidence.Count -eq 0) { [void]$failures.Add("${id}: evidence is empty"); continue }
    foreach ($relative in $evidence) {
        $pathText = [string]$relative
        $evidenceChecks++
        if ($pathText -match $forbidden) { [void]$failures.Add("${id}: forbidden evidence path $pathText"); continue }
        if (-not (Test-ContainedPath $workspace $pathText)) { [void]$failures.Add("${id}: evidence escapes workspace $pathText"); continue }
        $path = Join-Path $workspace ($pathText -replace '/', '\')
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("${id}: missing evidence $pathText") }
    }
}

if ($failures.Count -gt 0) { throw "architecture acceptance failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Criteria = $criteria.Count
    EvidenceChecks = $evidenceChecks
    CompletionClaimed = $false
    ExecutionState = $manifest.executionState
}
