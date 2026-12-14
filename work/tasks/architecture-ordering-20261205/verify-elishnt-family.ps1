[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ELISHNT-FAMILY.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$nodes = @($manifest.nodes)
$ids = @($nodes | ForEach-Object { [string]$_.id })

if ($manifest.schema -ne 1) { throw "Unsupported elishnt family schema: $($manifest.schema)" }
if (@($ids | Sort-Object -Unique).Count -ne $ids.Count) { [void]$problems.Add('duplicate node id') }
if ($ids -notcontains [string]$manifest.latestEvidence) { [void]$problems.Add('latestEvidence is not a node') }

foreach ($node in $nodes) {
    $full = Join-Path $workspaceRoot ([string]$node.path -replace '/', '\')
    $report = Join-Path $workspaceRoot ([string]$node.report -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { [void]$problems.Add("$($node.id): missing source"); continue }
    if (-not (Test-Path -LiteralPath $report -PathType Leaf)) { [void]$problems.Add("$($node.id): missing report") }
    $hash = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash
    if ($hash -ne [string]$node.sha256) { [void]$problems.Add("$($node.id): SHA-256 drift ($hash)") }
    $lines = @(Get-Content -LiteralPath $full).Count
    if ($lines -ne [int]$node.lines) { [void]$problems.Add("$($node.id): line count drift ($lines)") }
}

foreach ($edge in @($manifest.lineage)) {
    if ($ids -notcontains [string]$edge.child -or $ids -notcontains [string]$edge.parent) { [void]$problems.Add("lineage node missing: $($edge.child) -> $($edge.parent)"); continue }
    $child = $nodes | Where-Object { $_.id -eq $edge.child }
    $report = Join-Path $workspaceRoot ([string]$child.report -replace '/', '\')
    $text = (Get-Content -LiteralPath $report -Raw).ToLowerInvariant()
    if (-not $text.Contains(([string]$edge.reportToken).ToLowerInvariant())) { [void]$problems.Add("$($edge.child): report lacks lineage token $($edge.reportToken)") }
}

foreach ($check in @($manifest.equivalence)) {
    $left = $nodes | Where-Object { $_.id -eq [string]$check.left }
    $right = $nodes | Where-Object { $_.id -eq [string]$check.right }
    if ($null -eq $left -or $null -eq $right -or [string]$left.sha256 -ne [string]$right.sha256) { [void]$problems.Add("equivalence failed: $($check.left) != $($check.right)") }
}

$callerPath = Join-Path $workspaceRoot ([string]$manifest.stagedCaller.path -replace '/', '\')
if (-not (Test-Path -LiteralPath $callerPath -PathType Leaf)) { [void]$problems.Add('staged caller missing') }
else {
    $callerText = Get-Content -LiteralPath $callerPath -Raw
    foreach ($required in @($manifest.stagedCaller.requiredText)) { if (-not $callerText.Contains([string]$required)) { [void]$problems.Add("staged caller missing text: $required") } }
}

foreach ($script in @($manifest.excludedScripts)) {
    $full = Join-Path $workspaceRoot ([string]$script.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { [void]$problems.Add("excluded script missing: $($script.path)") }
    if ([string]$script.executionState -ne 'not-executed') { [void]$problems.Add("excluded script not marked not-executed: $($script.path)") }
}

if ($problems.Count -gt 0) { throw "elishnt family gate failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Nodes = $nodes.Count
    LineageEdges = @($manifest.lineage).Count
    EquivalenceChecks = @($manifest.equivalence).Count
    StagedCaller = $manifest.stagedCaller.path
    ExcludedScripts = @($manifest.excludedScripts).Count
    AuthorityState = $manifest.authorityState
    Scope = $manifest.scope
}
