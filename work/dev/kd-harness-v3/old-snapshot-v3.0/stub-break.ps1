# stub-break.ps1: test replacement for kdbreak.ps1 (ELISH_KD_BREAK_SCRIPT). Delivers a "Ctrl+C" to the stub via a file.
# Same parameters as kdbreak.ps1. ASCII-only file.
param([int]$TargetPid = 0, [string]$KdDir = '', [string]$Method = '', [string]$ResultFile = '')
$d = $env:ELISH_STUB_DIR
if (-not $d) { exit 1 }
Set-Content -LiteralPath (Join-Path $d 'stub-ctrlc') -Value $Method
Add-Content -LiteralPath (Join-Path $d 'stub-break-calls.txt') -Value ("{0} {1}" -f $TargetPid, $Method)
exit 0
