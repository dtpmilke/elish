[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'CHG-FAMILY.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { throw "Unsupported CHG family schema: $($manifest.schema)" }
$nodes = @($manifest.nodes)
$ids = @($nodes | ForEach-Object { [string]$_.id })
if (@($ids | Sort-Object -Unique).Count -ne $ids.Count) { [void]$problems.Add('duplicate node id') }
if (@($nodes | Where-Object { $_.state -eq 'active-local-candidate' }).Count -ne 1) { [void]$problems.Add('expected exactly one active-local-candidate') }
if (@($nodes | Where-Object { $_.state -eq 'release-derived' }).Count -ne 1) { [void]$problems.Add('expected exactly one release-derived node') }

foreach ($node in $nodes) {
    $source = Join-Path $workspaceRoot ([string]$node.source -replace '/', '\')
    $report = Join-Path $workspaceRoot ([string]$node.report -replace '/', '\')
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { [void]$problems.Add("$($node.id): missing source $($node.source)"); continue }
    if (-not (Test-Path -LiteralPath $report -PathType Leaf)) { [void]$problems.Add("$($node.id): missing report $($node.report)") }
    $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
    if ($hash -ne [string]$node.sha256) { [void]$problems.Add("$($node.id): SHA-256 drift ($hash)") }
    $lines = @(Get-Content -LiteralPath $source).Count
    if ($lines -ne [int]$node.lines) { [void]$problems.Add("$($node.id): line count drift ($lines)") }
}

foreach ($edge in @($manifest.lineage)) {
    if ($ids -notcontains [string]$edge.child) { [void]$problems.Add("lineage child missing: $($edge.child)"); continue }
    if ($ids -notcontains [string]$edge.parent) { [void]$problems.Add("lineage parent missing: $($edge.parent)"); continue }
    $child = $nodes | Where-Object { $_.id -eq $edge.child }
    $reportPath = Join-Path $workspaceRoot ([string]$child.report -replace '/', '\')
    $reportText = (Get-Content -LiteralPath $reportPath -Raw).ToLowerInvariant()
    if (-not $reportText.Contains(([string]$edge.reportToken).ToLowerInvariant())) {
        [void]$problems.Add("$($edge.child): report lacks lineage token $($edge.reportToken)")
    }
}

$local = $nodes | Where-Object { $_.id -eq [string]$manifest.equivalence.localCandidate }
$release = $nodes | Where-Object { $_.id -eq [string]$manifest.equivalence.releaseDerived }
if ($null -eq $local -or $null -eq $release -or [string]$local.sha256 -ne [string]$release.sha256) {
    [void]$problems.Add('local candidate and release source are not declared SHA-256 equivalent')
}

foreach ($caller in @($manifest.callers)) {
    $path = Join-Path $workspaceRoot ([string]$caller.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$problems.Add("caller missing: $($caller.path)"); continue }
    $text = Get-Content -LiteralPath $path -Raw
    if (-not $text.Contains([string]$caller.requiredText)) { [void]$problems.Add("caller text missing: $($caller.path) :: $($caller.requiredText)") }
}

if ($problems.Count -gt 0) { throw "chg family gate failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Nodes = $nodes.Count
    LineageEdges = @($manifest.lineage).Count
    ActiveLocalCandidate = $manifest.activeLocalCandidate
    ReleaseDerived = $manifest.equivalence.releaseDerived
    CallerChecks = @($manifest.callers).Count
    Scope = $manifest.scope
}
