[CmdletBinding()]
param(
    [switch]$RequireComplete
)

$ErrorActionPreference = 'Stop'
$TaskRoot = $PSScriptRoot
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'DEPENDENCY-GRAPH.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$registryPath = Join-Path $Workspace ($manifest.registry -replace '/', '\')
$registry = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
$allowedEdgeStatuses = @('documented', 'unresolved')
$allowedCoverageModes = @('partial', 'complete')
$moduleIds = @{}
$adjacency = @{}
$recordedAdjacency = @{}
$evidenceFiles = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$directEdgeModules = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$evidenceModules = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)

foreach ($module in @($registry.modules)) { $moduleIds[[string]$module.id] = $true }
if ($manifest.schema -ne 1) { $failures.Add("unsupported dependency graph schema: $($manifest.schema)") }
if ([string]$manifest.edgeDirection -ne 'consumer-to-dependency') { $failures.Add("unsupported edge direction: $($manifest.edgeDirection)") }
if ($allowedCoverageModes -notcontains [string]$manifest.coverage.mode) { $failures.Add("unsupported graph coverage mode: $($manifest.coverage.mode)") }
if ($allowedCoverageModes -notcontains [string]$manifest.coverage.dependencyEvidenceMode) { $failures.Add("unsupported dependency evidence mode: $($manifest.coverage.dependencyEvidenceMode)") }
function Check-Evidence([string]$relative, [string]$context) {
    if ([string]::IsNullOrWhiteSpace($relative)) { $failures.Add("${context}: empty evidence path"); return }
    if ($relative -match $forbidden) { $failures.Add("${context}: forbidden evidence path $relative"); return }
    $absolute = Join-Path $Workspace ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("${context}: missing evidence $relative"); return }
    [void]$evidenceFiles.Add($relative)
}
function Add-Edge([string]$from, [string]$to) {
    if (-not $adjacency.ContainsKey($from)) { $adjacency[$from] = [System.Collections.Generic.List[string]]::new() }
    $adjacency[$from].Add($to)
}
function Add-RecordedEdge([string]$from, [string]$to) {
    if (-not $recordedAdjacency.ContainsKey($from)) { $recordedAdjacency[$from] = [System.Collections.Generic.List[string]]::new() }
    if (-not $recordedAdjacency[$from].Contains($to)) { $recordedAdjacency[$from].Add($to) }
}

$allowedNodeKeys = @('from','to','kind','status','evidence','rationale')
foreach ($node in @($manifest.nodes)) {
    if (-not $moduleIds.ContainsKey([string]$node)) { $failures.Add("unknown graph node: $node") }
}
foreach ($duplicate in @($manifest.nodes | Group-Object | Where-Object Count -gt 1)) { $failures.Add("duplicate graph node: $($duplicate.Name)") }
$expectedUnmodeled = @($registry.modules | Where-Object { @($manifest.nodes) -notcontains [string]$_.id } | ForEach-Object { [string]$_.id } | Sort-Object)
$declaredUnmodeled = @($manifest.coverage.unmodeled | ForEach-Object { [string]$_ } | Sort-Object)
if (($expectedUnmodeled -join '|') -ne ($declaredUnmodeled -join '|')) {
    $failures.Add('coverage.unmodeled does not equal registry modules absent from graph nodes')
}

$edgeKeys = @{}
foreach ($edge in @($manifest.edges)) {
    foreach ($property in @($edge.PSObject.Properties.Name)) {
        if ($allowedNodeKeys -notcontains [string]$property) { $failures.Add("edge contains non-contract field: $property") }
    }
    $from = [string]$edge.from; $to = [string]$edge.to; $kind = [string]$edge.kind
    if ($kind -notmatch '^[a-z0-9]+(?:-[a-z0-9]+)*$') { $failures.Add("invalid edge kind: $kind") }
    if ($allowedEdgeStatuses -notcontains [string]$edge.status) { $failures.Add("invalid edge status for $from -> $to ($kind): $($edge.status)") }
    if ($kind -eq 'depends-on' -and [string]$edge.status -ne 'documented') { $failures.Add("depends-on edge must be documented: $from -> $to") }
    if ([string]$edge.status -eq 'unresolved' -and [string]::IsNullOrWhiteSpace([string]$edge.rationale)) { $failures.Add("unresolved edge requires rationale: $from -> $to ($kind)") }
    if (-not $moduleIds.ContainsKey($from)) { $failures.Add("edge from is not a registry module: $from") }
    if (-not $moduleIds.ContainsKey($to)) { $failures.Add("edge to is not a registry module: $to") }
    if ($from -eq $to) { $failures.Add("self-edge is forbidden: $from") }
    $key = "$kind|$from|$to"
    if ($edgeKeys.ContainsKey($key)) { $failures.Add("duplicate graph edge: $key") } else { $edgeKeys[$key] = $true }
    if (@($edge.evidence).Count -eq 0) { $failures.Add("edge has no evidence: $key") }
    foreach ($evidence in @($edge.evidence)) { Check-Evidence ([string]$evidence) "edge $key" }
    if ($moduleIds.ContainsKey($from)) { [void]$directEdgeModules.Add($from) }
    if ($moduleIds.ContainsKey($to)) { [void]$directEdgeModules.Add($to) }
    if ($moduleIds.ContainsKey($from) -and $moduleIds.ContainsKey($to) -and $from -ne $to) { Add-RecordedEdge $from $to }
    if ($kind -eq 'depends-on') { Add-Edge $from $to }
}

foreach ($source in @($manifest.lineageEvidence)) {
    Check-Evidence ([string]$source.path) 'lineage source'
    if ($source.verifier) { Check-Evidence ([string]$source.verifier) 'lineage verifier' }
    if (-not $moduleIds.ContainsKey([string]$source.module)) { $failures.Add("lineage module is not in registry: $($source.module)") } else { [void]$evidenceModules.Add([string]$source.module) }
    $absolute = Join-Path $Workspace ([string]$source.path -replace '/', '\')
    if ([string]$source.path -like '*.json' -and (Test-Path -LiteralPath $absolute -PathType Leaf)) {
        $obj = Get-Content -LiteralPath $absolute -Raw | ConvertFrom-Json
        $actual = @($obj.lineage).Count
        if ($actual -ne [int]$source.edges) { $failures.Add("$($source.path): expected $($source.edges) lineage edges, found $actual") }
    }
}
foreach ($source in @($manifest.callerEvidence)) {
    Check-Evidence ([string]$source.path) 'caller source'
    $absolute = Join-Path $Workspace ([string]$source.path -replace '/', '\')
    if (Test-Path -LiteralPath $absolute -PathType Leaf) {
        $obj = Get-Content -LiteralPath $absolute -Raw | ConvertFrom-Json
        if ([string]$source.mode -eq 'module-groups') {
            foreach ($module in @($source.modules)) {
                if (-not $moduleIds.ContainsKey([string]$module)) { $failures.Add("caller module is not in registry: $module") }
                if (@($manifest.nodes) -notcontains [string]$module) { $failures.Add("caller module is not a graph node: $module") }
                if ($moduleIds.ContainsKey([string]$module)) { [void]$evidenceModules.Add([string]$module) }
            }
            $actual = @($obj.modules | ForEach-Object { $_.groups } | ForEach-Object { $_ }).Count
        } else {
            if (-not $moduleIds.ContainsKey([string]$source.module)) { $failures.Add("caller module is not in registry: $($source.module)") }
            if ($moduleIds.ContainsKey([string]$source.module)) { [void]$evidenceModules.Add([string]$source.module) }
            $actual = @($obj.groups).Count
        }
        if ($actual -ne [int]$source.groups) { $failures.Add("$($source.path): expected $($source.groups) groups, found $actual") }
    }
}
foreach ($source in @($manifest.moduleEvidence)) {
    Check-Evidence ([string]$source.path) 'module evidence'
    foreach ($module in @($source.modules)) {
        if (-not $moduleIds.ContainsKey([string]$module)) { $failures.Add("module evidence is not in registry: $module") }
        if (@($manifest.nodes) -notcontains [string]$module) { $failures.Add("module evidence is not a graph node: $module") }
        if ($moduleIds.ContainsKey([string]$module)) { [void]$evidenceModules.Add([string]$module) }
    }
    $absolute = Join-Path $Workspace ([string]$source.path -replace '/', '\')
    if (Test-Path -LiteralPath $absolute -PathType Leaf) {
        $obj = Get-Content -LiteralPath $absolute -Raw | ConvertFrom-Json
        if ($source.PSObject.Properties.Name -contains 'count') {
            $actual = @($obj.modules).Count
            if ($actual -ne [int]$source.count) { $failures.Add("$($source.path): expected $($source.count) modules, found $actual") }
        }
    }
}

$policyModules = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($module in @($registry.modules | Where-Object { [string]$_.authorityState -eq 'policy-gate' })) {
    [void]$policyModules.Add([string]$module.id)
}
$evidenceOnlyModules = @($registry.modules | Where-Object {
    $id = [string]$_.id
    $evidenceModules.Contains($id) -and -not $directEdgeModules.Contains($id)
} | ForEach-Object { [string]$_.id } | Sort-Object)
$unclassifiedModules = @($registry.modules | Where-Object {
    $id = [string]$_.id
    -not $directEdgeModules.Contains($id) -and -not $evidenceModules.Contains($id) -and -not $policyModules.Contains($id)
} | ForEach-Object { [string]$_.id } | Sort-Object)
if ($unclassifiedModules.Count -gt 0) {
    $failures.Add("non-policy modules lack edge/evidence disposition: $($unclassifiedModules -join ', ')")
}

$cycles = [System.Collections.Generic.List[string]]::new()
function Find-Cycles($graph) {
    $visiting = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $finished = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $found = [System.Collections.Generic.List[string]]::new()
    function Visit-Graph([string]$node, [System.Collections.Generic.List[string]]$stack) {
        if ($visiting.Contains($node)) { $found.Add(($stack + @($node)) -join ' -> '); return }
        if ($finished.Contains($node)) { return }
        [void]$visiting.Add($node); $stack.Add($node)
        if ($graph.ContainsKey($node)) {
            foreach ($next in @($graph[$node])) { Visit-Graph ([string]$next) $stack }
        }
        $stack.RemoveAt($stack.Count - 1); [void]$visiting.Remove($node); [void]$finished.Add($node)
    }
    foreach ($node in @($graph.Keys)) { Visit-Graph ([string]$node) ([System.Collections.Generic.List[string]]::new()) }
    return $found
}
$cycles = Find-Cycles $adjacency
$recordedCycles = Find-Cycles $recordedAdjacency
foreach ($cycle in $cycles) { $failures.Add("dependency cycle: $cycle") }
foreach ($cycle in $recordedCycles) { $failures.Add("recorded contract graph cycle: $cycle") }
if ($RequireComplete -and ($manifest.coverage.mode -ne 'complete' -or $manifest.coverage.dependencyEvidenceMode -ne 'complete' -or $expectedUnmodeled.Count -gt 0)) {
    $failures.Add("complete graph required but coverage is $($manifest.coverage.mode), dependency evidence is $($manifest.coverage.dependencyEvidenceMode), with $($expectedUnmodeled.Count) unmodeled modules")
}

if ($failures.Count -gt 0) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$($_)" }
    exit 2
}

[pscustomobject]@{
    Result = 'PASS'
    GraphCoverage = $manifest.coverage.mode.ToUpperInvariant()
    NodeCoverage = if ($expectedUnmodeled.Count -eq 0) { 'COMPLETE' } else { 'PARTIAL' }
    DependencyEvidence = $manifest.coverage.dependencyEvidenceMode.ToUpperInvariant()
    Mode = if ($RequireComplete) { 'require-complete' } else { 'inventory' }
    Nodes = @($manifest.nodes).Count
    DependencyEdges = @($manifest.edges | Where-Object kind -eq 'depends-on').Count
    CandidateEdges = @($manifest.edges | Where-Object kind -ne 'depends-on').Count
    RecordedEdgeCount = @($manifest.edges).Count
    LineageEvidenceEdges = (@($manifest.lineageEvidence | Measure-Object -Property edges -Sum).Sum)
    CallerEvidenceGroups = (@($manifest.callerEvidence | Measure-Object -Property groups -Sum).Sum)
    ModuleEvidenceModules = (@($manifest.moduleEvidence | Measure-Object -Property count -Sum).Sum)
    ModuleEvidenceRecords = @($manifest.moduleEvidence).Count
    EvidenceFiles = $evidenceFiles.Count
    UnmodeledModules = $expectedUnmodeled.Count
    UnmodeledNonPolicyModules = @($registry.modules | Where-Object { $_.authorityState -ne 'policy-gate' -and $expectedUnmodeled -contains [string]$_.id }).Count
    DirectEdgeModules = $directEdgeModules.Count
    EvidenceOnlyModules = $evidenceOnlyModules.Count
    PolicyBoundaryModules = $policyModules.Count
    UnclassifiedModules = $unclassifiedModules.Count
    Cycles = $cycles.Count
    RecordedContractCycles = $recordedCycles.Count
    GlobalCycleProof = 'NOT_CLAIMED'
    RecordedCycleProof = 'COMPLETE_FOR_RECORDED_EDGES'
    Scope = $manifest.scope
}
