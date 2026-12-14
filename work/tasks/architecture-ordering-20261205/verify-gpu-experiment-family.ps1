[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'GPU-EXPERIMENT-FAMILY.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { [void]$problems.Add("unsupported schema: $($manifest.schema)") }
if ([string]$manifest.executionPolicy -ne 'not-executed') { [void]$problems.Add('execution policy must remain not-executed') }

$expected = @('d6-gpu','d6-gpu-s4','elishgpu','elishgpu-d','gpu-clean','gpu-cp-init','gpu-prep-acpi','gpu-qcdx-p1b','gpu-qcdx-p1c','gpu-qcdx-p2','pep-gpu0-12comp')
$actual = @(Get-ChildItem -LiteralPath (Join-Path $workspaceRoot 'work\dev') -Directory | Where-Object { $_.Name -in $expected } | ForEach-Object { $_.Name } | Sort-Object)
if (($actual -join '|') -ne (@($expected | Sort-Object) -join '|')) { [void]$problems.Add('GPU directory coverage drifted from manifest') }

foreach ($entry in @($manifest.sourceCandidates)) {
    $absolute = Join-Path $workspaceRoot ($entry.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Container)) { [void]$problems.Add("missing source candidate: $($entry.path)") }
    if ([string]$entry.executionState -ne 'not-executed') { [void]$problems.Add("$($entry.path): execution must remain not-executed") }
}
foreach ($entry in @($manifest.patchAndEvidence)) {
    $absolute = Join-Path $workspaceRoot ($entry.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Container)) { [void]$problems.Add("missing patch/evidence boundary: $($entry.path)") }
}

$pairs = @(
    @('work/dev/elishgpu/elishgpu.inf','work/dev/elishgpu-d/elishgpu.inf'),
    @('work/dev/elishgpu/elishgpu_system.cmd','work/dev/elishgpu-d/elishgpu_system.cmd'),
    @('work/dev/elishgpu/build-elishgpu.ps1','work/dev/elishgpu-d/build-elishgpu.ps1')
)
foreach ($pair in $pairs) {
    $left = Join-Path $workspaceRoot ($pair[0] -replace '/', '\')
    $right = Join-Path $workspaceRoot ($pair[1] -replace '/', '\')
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $left).Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $right).Hash) { [void]$problems.Add("shared GPU helper diverged: $($pair[0]) <> $($pair[1])") }
}

if ($problems.Count -gt 0) { throw "GPU experiment family boundary failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    GpuDirectories = $actual.Count
    SourceCandidates = @($manifest.sourceCandidates).Count
    PatchAndEvidenceBranches = @($manifest.patchAndEvidence).Count
    SharedHelperEquivalence = 'PASS'
    ExecutionPolicy = $manifest.executionPolicy
    Scope = $manifest.scope
}
