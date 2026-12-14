[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'OBSERVABILITY-CONTRACTS.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$moduleIds = @($registry.modules | ForEach-Object { [string]$_.id })
$allowedStatuses = @('ambiguous', 'writer-identified-owner-unapproved')
$forbidden = '(?i)(^|[\/])(secrets|backup|work[\/]runs|work[\/]dev[\/]signed)([\/]|$)'

if ($manifest.schema -ne 1) { $failures.Add("unsupported schema: $($manifest.schema)") }
if ([string]$manifest.executionState -ne 'not-executed') { $failures.Add('executionState must remain not-executed') }
if ([bool]$manifest.canonicalClaim) { $failures.Add('observability contract must not claim a canonical owner') }
foreach ($module in @($manifest.modules)) {
    if ($moduleIds -notcontains [string]$module) { $failures.Add("unknown module: $module") }
}

$artifactIds = @{}
$artifactPaths = @{}
$artifactsByModule = @{}
foreach ($artifact in @($manifest.artifacts)) {
    $id = [string]$artifact.id
    $module = [string]$artifact.module
    $pathPattern = [string]$artifact.pathPattern
    if ([string]::IsNullOrWhiteSpace($id) -or $artifactIds.ContainsKey($id)) { $failures.Add("duplicate or empty artifact id: $id") } else { $artifactIds[$id] = $true }
    if ($moduleIds -notcontains $module) { $failures.Add("artifact has unknown module: $id -> $module") }
    if (-not $artifactPaths.ContainsKey($pathPattern)) { $artifactPaths[$pathPattern] = $id } else { $failures.Add("duplicate observability path: $pathPattern") }
    if ($allowedStatuses -notcontains [string]$artifact.status) { $failures.Add("invalid artifact status: $id") }
    if ($null -ne $artifact.owner) { $failures.Add("owner must remain null until approval: $id") }
    if (-not $artifactsByModule.ContainsKey($module)) { $artifactsByModule[$module] = 0 }
    $artifactsByModule[$module]++

    $evidenceSet = @{}
    foreach ($relative in @($artifact.evidence)) {
        $relative = [string]$relative
        if ([string]::IsNullOrWhiteSpace($relative) -or $relative -match $forbidden) { $failures.Add("invalid artifact evidence: $id -> $relative"); continue }
        $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing artifact evidence: $id -> $relative") }
        $evidenceSet[$relative] = $true
    }
    foreach ($role in @('writers', 'readers')) {
        $paths = @($artifact.$role)
        if ($role -eq 'writers' -and $paths.Count -eq 0) { $failures.Add("artifact has no writers: $id") }
        if (@($paths | Sort-Object -Unique).Count -ne $paths.Count) { $failures.Add("duplicate ${role}: $id") }
        foreach ($relative in $paths) {
            $relative = [string]$relative
            if ([string]::IsNullOrWhiteSpace($relative) -or $relative -match $forbidden) { $failures.Add("invalid $role path: $id -> $relative"); continue }
            $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
            if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $role path: $id -> $relative") }
            if (-not $evidenceSet.ContainsKey($relative)) { $failures.Add("$role path is not listed as evidence: $id -> $relative") }
        }
    }
}

foreach ($empty in @($manifest.emptyArtifactModules)) {
    $module = [string]$empty.module
    if ($moduleIds -notcontains $module) { $failures.Add("unknown empty-artifact module: $module") }
    if ($artifactsByModule.ContainsKey($module)) { $failures.Add("module has both artifacts and empty declaration: $module") }
    if ([string]::IsNullOrWhiteSpace([string]$empty.reason)) { $failures.Add("empty-artifact reason missing: $module") }
    foreach ($relative in @($empty.evidence)) {
        $relative = [string]$relative
        if ($relative -match $forbidden) { $failures.Add("forbidden empty-artifact evidence: $relative"); continue }
        if (-not (Test-Path -LiteralPath (Join-Path $workspaceRoot ($relative -replace '/', '\')) -PathType Leaf)) { $failures.Add("missing empty-artifact evidence: $relative") }
    }
}

if ($failures.Count -gt 0) { throw "observability contract audit failed:`n$($failures -join "`n")" }
[pscustomobject]@{
    Result = 'PASS'
    Artifacts = @($manifest.artifacts).Count
    Modules = @($manifest.modules).Count
    EmptyArtifactModules = @($manifest.emptyArtifactModules).Count
    Writers = (@($manifest.artifacts | ForEach-Object { @($_.writers).Count } | Measure-Object -Sum).Sum)
    Readers = (@($manifest.artifacts | ForEach-Object { @($_.readers).Count } | Measure-Object -Sum).Sum)
    ExecutionState = $manifest.executionState
    Scope = $manifest.scope
}
