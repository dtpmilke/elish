[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'GPU-EXPERIMENT-CALLERS.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { throw "Unsupported GPU caller schema: $($manifest.schema)" }
if (-not [string]::IsNullOrWhiteSpace([string]$manifest.canonicalPublic)) {
    $failures.Add('canonicalPublic must remain null until the GPU source decision is resolved')
}
$allowed = @('candidate-source', 'device-orchestration-consumer', 'historical-evidence')
$groupCount = 0
foreach ($group in @($manifest.groups)) {
    $groupCount++
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
        if ([string]$relative -like 'work/dev/signed/*' -or [string]$relative -like 'work/runs/*' -or [string]$relative -like 'secrets/*' -or [string]$relative -like 'backup/*') {
            $failures.Add("protected path is not allowed: $relative")
        }
    }
}

$pack2 = Get-Content -LiteralPath (Join-Path $Workspace 'work\dev\pack2\pack2.ps1') -Raw
$push = Get-Content -LiteralPath (Join-Path $Workspace 'work\dev\pack2\pack2-push.sh') -Raw
foreach ($name in @('elishgpu-a.sys', 'elishgpu-d.sys')) {
    if ($pack2 -notmatch [regex]::Escape($name)) { $failures.Add("pack2.ps1 does not reference $name") }
    if ($push -notmatch [regex]::Escape($name)) { $failures.Add("pack2-push.sh does not reference $name") }
}
$baseSource = Join-Path $Workspace 'work\dev\elishgpu\src\elishgpu.c'
$debugSource = Join-Path $Workspace 'work\dev\elishgpu-d\src\elishgpu.c'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $baseSource).Hash -eq (Get-FileHash -Algorithm SHA256 -LiteralPath $debugSource).Hash) {
    $failures.Add('GPU candidate source files unexpectedly became equivalent')
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$($_)" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output "Groups=$groupCount"
Write-Output 'CanonicalPublic=UNRESOLVED'
Write-Output 'Pack2Candidates=elishgpu-a.sys,elishgpu-d.sys'
Write-Output 'CandidateSourceEquivalence=SEPARATE'
Write-Output 'ExecutionState=NOT-EXECUTED'
