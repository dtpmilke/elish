$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$wpr = (Get-Command wpr.exe).Source
$etl = 'C:\Games\elish-REDACTED-185547.etl'
if (Test-Path -LiteralPath $etl) { throw 'Existing trace will not be overwritten' }
$status = & $wpr -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'Recording state not idle' }
& $wpr -start CPU -start DesktopComposition
if ($LASTEXITCODE -ne 0) { throw 'Could not start WPR profiles' }
try {
    "TRACE_START=$([DateTimeOffset]::Now.ToString('o'))"
    Start-Sleep -Seconds 12
    $probePath = 'C:\Games\elish-REDACTED-185547-probe.ps1'
    try {
        & ([scriptblock]::Create([IO.File]::ReadAllText($probePath)))
    } catch { "FOCUS_PROBE_ERROR=$($_.Exception.Message)" }
    finally { Remove-Item -LiteralPath $probePath }
    Start-Sleep -Seconds 15
} finally {
    "TRACE_STOP_REQUEST=$([DateTimeOffset]::Now.ToString('o'))"
    & $wpr -stop $etl 'Explorer foreground lag; time correlation, no changes to display/drivers'
    if ($LASTEXITCODE -ne 0) { throw 'WPR stop failed; do not blindly cancel or restart' }
}
$file = Get-Item -LiteralPath $etl
if ($file.Length -lt 4096) { throw 'Trace is empty' }
"TRACE_SAVED_BYTES=$($file.Length)"
"TRACE_SHA256=$((Get-FileHash -LiteralPath $etl).Hash)"
