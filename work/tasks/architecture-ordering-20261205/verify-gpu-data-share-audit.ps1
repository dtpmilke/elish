[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'GPU-DATA-SHARE-AUDIT.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
function Resolve-WorkspacePath([string]$relative) { Join-Path $workspace ($relative -replace '/', '\') }

if ([int]$manifest.schema -ne 1 -or [string]$manifest.executionState -ne 'not-executed' -or [bool]$manifest.canonical) { [void]$failures.Add('manifest policy state drift') }
$listed = @($manifest.artifacts | ForEach-Object { [string]$_.path })
$actual = @(Get-ChildItem -LiteralPath (Resolve-WorkspacePath 'data/share/gpu') -File | ForEach-Object { $_.FullName.Substring($workspace.Length + 1).Replace('\','/') } | Sort-Object)
if (@($listed | Sort-Object) -join '|' -cne ($actual -join '|')) { [void]$failures.Add('GPU artifact inventory drift') }
foreach ($artifact in @($manifest.artifacts)) {
    $path = Resolve-WorkspacePath ([string]$artifact.path)
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("missing $($artifact.path)"); continue }
    $item = Get-Item -LiteralPath $path
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
    if ([int64]$artifact.size -ne [int64]$item.Length) { [void]$failures.Add("size drift $($artifact.path)") }
    if ([string]$artifact.sha256 -cne $hash) { [void]$failures.Add("hash drift $($artifact.path)") }
    $bytes = [IO.File]::ReadAllBytes($path)
    if ($bytes.Length -lt 0x40 -or $bytes[0] -ne 0x4D -or $bytes[1] -ne 0x5A) { [void]$failures.Add("missing MZ $($artifact.path)"); continue }
    $pe = [BitConverter]::ToUInt32($bytes,0x3C)
    if ($pe -gt ($bytes.Length - 4) -or $bytes[$pe] -ne 0x50 -or $bytes[$pe+1] -ne 0x45 -or $bytes[$pe+2] -ne 0 -or $bytes[$pe+3] -ne 0) { [void]$failures.Add("missing PE $($artifact.path)") }
}
foreach ($family in @($manifest.artifacts | Group-Object family)) {
    $states = @($family.Group | ForEach-Object { [string]$_.signatureState })
    if ($states -notcontains 'signed' -or $states -notcontains 'unsigned') { [void]$failures.Add("$($family.Name): signed/unsigned pair incomplete") }
}
$gpu = @($registry.modules | Where-Object { $_.id -eq 'gpu-patchers' }) | Select-Object -First 1
if ($null -eq $gpu) { [void]$failures.Add('gpu-patchers module missing') }
else {
    $paths = @($gpu.paths | ForEach-Object { [string]$_.path })
    foreach ($required in @('data/share/gpu','work/tasks/architecture-ordering-20261205/GPU-DATA-SHARE-AUDIT.json','work/tasks/architecture-ordering-20261205/verify-gpu-data-share-audit.ps1')) { if ($paths -notcontains $required) { [void]$failures.Add("registry missing $required") } }
}
if ($failures.Count -gt 0) { throw "GPU data/share audit failed:`n$($failures -join "`n")" }
[pscustomobject]@{ Result='PASS'; Artifacts=@($manifest.artifacts).Count; Families=@($manifest.artifacts | Group-Object family).Count; ExecutionState=[string]$manifest.executionState; Canonical=[bool]$manifest.canonical; DeviceAction='not-executed' }
