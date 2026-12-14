[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'SMMU-HUPCF-AUDIT.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'

function Resolve-File([string]$relative) {
    if ($relative -match $forbidden) { [void]$problems.Add("forbidden path: $relative"); return $null }
    $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { [void]$problems.Add("missing: $relative"); return $null }
    return $absolute
}

function Convert-HexToBytes([string]$hex) {
    $normalized = ($hex -replace '\s', '')
    if (($normalized.Length % 2) -ne 0 -or $normalized -notmatch '^[0-9A-Fa-f]*$') {
        throw "invalid hex string: $hex"
    }
    $bytes = New-Object byte[] ($normalized.Length / 2)
    for ($i = 0; $i -lt $bytes.Length; $i++) {
        $bytes[$i] = [Convert]::ToByte($normalized.Substring($i * 2, 2), 16)
    }
    return $bytes
}

if ([string]$manifest.authorityState -ne 'active-investigation') { [void]$problems.Add('authority must remain active-investigation') }
if ([string]$manifest.callerStatus -ne 'no-package-or-runtime-caller-claimed') { [void]$problems.Add('caller status changed') }

$srcPath = Resolve-File ([string]$manifest.input.path)
$dstPath = Resolve-File ([string]$manifest.output.path)
if ($srcPath -and (Get-FileHash -LiteralPath $srcPath -Algorithm SHA1).Hash -ne [string]$manifest.input.sha1) { [void]$problems.Add('input SHA1 mismatch') }
if ($dstPath -and (Get-FileHash -LiteralPath $dstPath -Algorithm SHA1).Hash -ne [string]$manifest.output.sha1) { [void]$problems.Add('output SHA1 mismatch') }

if ($srcPath -and $dstPath) {
    $src = [IO.File]::ReadAllBytes($srcPath)
    $dst = [IO.File]::ReadAllBytes($dstPath)
    if ($src.Length -ne $dst.Length) { [void]$problems.Add('input/output length mismatch') }
    $offset = [int]$manifest.patch.fileOffset
    $old = Convert-HexToBytes ([string]$manifest.patch.oldBytes)
    $new = Convert-HexToBytes ([string]$manifest.patch.newBytes)
    for ($i = 0; $i -lt $old.Length; $i++) {
        if ($src[$offset + $i] -ne $old[$i]) { [void]$problems.Add("source patch bytes mismatch at $($offset + $i)") }
        if ($dst[$offset + $i] -ne $new[$i]) { [void]$problems.Add("output patch bytes mismatch at $($offset + $i)") }
    }
    $peOffset = [BitConverter]::ToInt32($src, 0x3c)
    $checksumOffset = $peOffset + 0x58
    $allowed = [System.Collections.Generic.HashSet[int]]::new()
    for ($i = 0; $i -lt 4; $i++) { [void]$allowed.Add($offset + $i); [void]$allowed.Add($checksumOffset + $i) }
    $diffs = [System.Collections.Generic.List[int]]::new()
    for ($i = 0; $i -lt $src.Length; $i++) { if ($src[$i] -ne $dst[$i]) { [void]$diffs.Add($i) } }
    foreach ($i in $diffs) { if (-not $allowed.Contains($i)) { [void]$problems.Add("stray output modification at 0x$('{0:X}' -f $i)") } }
    if ($diffs.Count -lt 4) { [void]$problems.Add('expected instruction change is incomplete') }
}

if ([string]$manifest.executionPolicy.state -ne 'not-executed') { [void]$problems.Add('execution policy must remain not-executed') }
foreach ($relative in @($manifest.executionPolicy.paths)) { [void](Resolve-File ([string]$relative)) }

if ($problems.Count -gt 0) { throw "smmu-hupcf audit failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Variant = $manifest.variant
    InputSHA1 = $manifest.input.sha1
    OutputSHA1 = $manifest.output.sha1
    FileOffset = ('0x{0:X}' -f $manifest.patch.fileOffset)
    ExecutionPolicy = $manifest.executionPolicy.state
}
