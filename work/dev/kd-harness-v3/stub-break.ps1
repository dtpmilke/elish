# stub-break.ps1: test replacement for kdbreak.ps1 (ELISH_KD_BREAK_SCRIPT). Delivers a "Ctrl+C" to the stub via a file.
# Same parameters as kdbreak.ps1. ASCII-only file.
param([int]$TargetPid = 0, [string]$KdDir = '', [string]$Method = '', [string]$ResultFile = '')
$d = $env:ELISH_STUB_DIR
if (-not $d) { exit 1 }
Set-Content -LiteralPath (Join-Path $d 'stub-ctrlc') -Value $Method
for ($i = 0; $i -lt 50; $i++) { try { $fs = [IO.File]::Open((Join-Path $d 'stub-break-calls.txt'), [IO.FileMode]::Append, [IO.FileAccess]::Write, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)); try { $bb = [Text.Encoding]::ASCII.GetBytes(("{0} {1}`r`n" -f $TargetPid, $Method)); $fs.Write($bb, 0, $bb.Length) } finally { $fs.Dispose() }; break } catch { Start-Sleep -Milliseconds 20 } }
exit 0
