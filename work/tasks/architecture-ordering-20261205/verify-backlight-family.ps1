[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'BACKLIGHT-FAMILY.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$nodes = @($manifest.nodes)
$ids = @($nodes | ForEach-Object { [string]$_.id })

if ($manifest.schema -ne 1) { throw "Unsupported backlight family schema: $($manifest.schema)" }
if (@($ids | Sort-Object -Unique).Count -ne $ids.Count) { [void]$problems.Add('duplicate node id') }

foreach ($node in $nodes) {
    $full = Join-Path $workspaceRoot ([string]$node.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { [void]$problems.Add("$($node.id): missing path $($node.path)"); continue }
    $hash = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash
    if ($hash -ne [string]$node.sha256) { [void]$problems.Add("$($node.id): SHA-256 drift ($hash)") }
    $lines = @(Get-Content -LiteralPath $full).Count
    if ($lines -ne [int]$node.lines) { [void]$problems.Add("$($node.id): line count drift ($lines)") }
    if (-not [string]::IsNullOrWhiteSpace([string]$node.report)) {
        $report = Join-Path $workspaceRoot ([string]$node.report -replace '/', '\')
        if (-not (Test-Path -LiteralPath $report -PathType Leaf)) { [void]$problems.Add("$($node.id): missing report $($node.report)") }
    }
}

foreach ($edge in @($manifest.lineage)) {
    if ($ids -notcontains [string]$edge.child -or $ids -notcontains [string]$edge.parent) {
        [void]$problems.Add("lineage node missing: $($edge.child) -> $($edge.parent)"); continue
    }
    $child = $nodes | Where-Object { $_.id -eq $edge.child }
    if ([string]::IsNullOrWhiteSpace([string]$child.report)) { [void]$problems.Add("$($edge.child): lineage has no report"); continue }
    $reportPath = Join-Path $workspaceRoot ([string]$child.report -replace '/', '\')
    $reportText = (Get-Content -LiteralPath $reportPath -Raw).ToLowerInvariant()
    if (-not $reportText.Contains(([string]$edge.reportToken).ToLowerInvariant())) {
        [void]$problems.Add("$($edge.child): report lacks lineage token $($edge.reportToken)")
    }
}

foreach ($check in @($manifest.equivalence)) {
    $left = $nodes | Where-Object { $_.id -eq [string]$check.left }
    $right = $nodes | Where-Object { $_.id -eq [string]$check.right }
    if ($null -eq $left -or $null -eq $right -or [string]$left.sha256 -ne [string]$right.sha256) {
        [void]$problems.Add("equivalence failed: $($check.left) != $($check.right)")
    }
}

foreach ($caller in @($manifest.observationCallers)) {
    $full = Join-Path $workspaceRoot ([string]$caller.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { [void]$problems.Add("caller missing: $($caller.path)"); continue }
    if (-not (Get-Content -LiteralPath $full -Raw).Contains([string]$caller.requiredText)) { [void]$problems.Add("caller text missing: $($caller.path)") }
}

foreach ($script in @($manifest.excludedLiveScripts)) {
    $full = Join-Path $workspaceRoot ([string]$script.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { [void]$problems.Add("excluded script missing: $($script.path)") }
    if ([string]$script.executionState -ne 'not-executed') { [void]$problems.Add("excluded script is not marked not-executed: $($script.path)") }
}

if ($problems.Count -gt 0) { throw "backlight family gate failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Nodes = $nodes.Count
    LineageEdges = @($manifest.lineage).Count
    EquivalenceChecks = @($manifest.equivalence).Count
    ObservationCallers = @($manifest.observationCallers).Count
    LiveScriptsExcluded = @($manifest.excludedLiveScripts).Count
    Scope = $manifest.scope
}
