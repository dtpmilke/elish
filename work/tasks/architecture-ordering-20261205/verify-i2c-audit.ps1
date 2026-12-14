[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'I2C-AUDIT.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

function Resolve-WorkspacePath([string]$relative) { Join-Path $workspace ($relative -replace '/', '\') }
function Test-PeImage([string]$relative, [string]$context) {
    $path = Resolve-WorkspacePath $relative
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("${context}: missing PE $relative"); return }
    $bytes = [IO.File]::ReadAllBytes($path)
    if ($bytes.Length -lt 0x40 -or $bytes[0] -ne 0x4D -or $bytes[1] -ne 0x5A) { [void]$failures.Add("${context}: missing MZ $relative"); return }
    $peOffset = [BitConverter]::ToUInt32($bytes, 0x3C)
    if ($peOffset -gt ($bytes.Length - 4) -or $bytes[$peOffset] -ne 0x50 -or $bytes[$peOffset + 1] -ne 0x45 -or $bytes[$peOffset + 2] -ne 0 -or $bytes[$peOffset + 3] -ne 0) { [void]$failures.Add("${context}: missing PE signature $relative") }
}

if ([int]$manifest.schema -ne 1 -or [string]$manifest.executionState -ne 'not-executed') { [void]$failures.Add('manifest schema or execution state drift') }
foreach ($module in @($manifest.modules)) {
    foreach ($file in @($module.files)) {
        $path = Resolve-WorkspacePath ([string]$file.path)
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("$($module.id): missing $($file.path)"); continue }
        $item = Get-Item -LiteralPath $path
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
        if ([int64]$file.size -ne [int64]$item.Length) { [void]$failures.Add("$($module.id): size drift $($file.path)") }
        if ([string]$file.sha256 -cne $hash) { [void]$failures.Add("$($module.id): hash drift $($file.path)") }
        if (@('driver','artifact') -contains [string]$file.role) { Test-PeImage ([string]$file.path) ([string]$module.id) }
    }
    foreach ($source in @($module.sourceEvidence)) {
        if (-not (Test-Path -LiteralPath (Resolve-WorkspacePath ([string]$source)))) { [void]$failures.Add("$($module.id): missing source evidence $source") }
    }
}

$qci2c = @($manifest.modules | Where-Object { $_.id -eq 'driver.qci2c' }) | Select-Object -First 1
$qciInf = Get-Content -LiteralPath (Resolve-WorkspacePath 'data/share/i2c/qci2c/qci2c8250.inf') -Raw
foreach ($required in @($qci2c.infContract)) { if ($qciInf -notmatch [regex]::Escape([string]$required)) { [void]$failures.Add("driver.qci2c: INF contract missing $required") } }

$sourceModule = @($registry.modules | Where-Object { $_.id -eq 'driver.qci2c' }) | Select-Object -First 1
$probeModule = @($registry.modules | Where-Object { $_.id -eq 'driver.cs35probe' }) | Select-Object -First 1
if ($null -eq $sourceModule -or $null -eq $probeModule) { [void]$failures.Add('registry module missing') }
else {
    $qciPaths = @($sourceModule.paths | ForEach-Object { [string]$_.path })
    foreach ($required in @('data/share/i2c/qci2c','data/share/i2c/qci2c/qci2c8250.inf','data/share/i2c/qci2c/qci2c8250.sys','data/share/i2c/qci2c/qci2c8250.cat')) { if ($qciPaths -notcontains $required) { [void]$failures.Add("registry missing qci2c path $required") } }
    $probePaths = @($probeModule.paths | ForEach-Object { [string]$_.path })
    if ($probePaths -notcontains 'data/share/i2c/cs35probe.sys') { [void]$failures.Add('registry missing cs35probe artifact') }
}

if ($failures.Count -gt 0) { throw "I2C audit failed:`n$($failures -join "`n")" }
[pscustomobject]@{
    Result = 'PASS'
    Modules = @($manifest.modules).Count
    Qci2cClosure = [bool]$qci2c.packageClosureComplete
    Cs35ProbeClosure = [bool](@($manifest.modules | Where-Object { $_.id -eq 'driver.cs35probe' }).packageClosureComplete)
    ExecutionState = [string]$manifest.executionState
    DeviceAction = 'not-executed'
}
