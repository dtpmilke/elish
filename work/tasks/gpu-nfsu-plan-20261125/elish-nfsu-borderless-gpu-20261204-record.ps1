$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$wpr=(Get-Command wpr.exe -ErrorAction Stop).Source
$base='C:\Games\elish-nfsu-borderless-gpu-20261204'
$etl="$base.etl"
$ready="$base.ready"
$stop="$base.stop"
$tempDir="$base-wpr"
foreach ($path in @($etl,$ready,$stop,$tempDir)) {
    if (Test-Path -LiteralPath $path) { throw "Existing capture path: $path" }
}
$status=& $wpr -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'WPR is busy' }
New-Item -ItemType Directory -Path $tempDir | Out-Null
& $wpr -start GPU -filemode -recordtempto $tempDir
if ($LASTEXITCODE -ne 0) { throw 'Could not start GPU profile' }
try {
    $time=[DateTimeOffset]::Now.ToString('o')
    "TRACE_START=$time"
    $time | Set-Content -LiteralPath $ready -Encoding ASCII
    $clock=[Diagnostics.Stopwatch]::StartNew()
    while (!(Test-Path -LiteralPath $stop) -and $clock.Elapsed.TotalSeconds -lt 240) { Start-Sleep -Seconds 1 }
} finally {
    "TRACE_STOP_REQUEST=$([DateTimeOffset]::Now.ToString('o'))"
    & $wpr -stop $etl 'NFS Underground controlled run; GPU events and frame presentation'
    if ($LASTEXITCODE -ne 0) { throw 'WPR stop failed; inspect capture state' }
    foreach ($path in @($ready,$stop)) { if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path } }
}
"TRACE_SAVED_BYTES=$((Get-Item -LiteralPath $etl).Length)"
"TRACE_SHA256=$((Get-FileHash -LiteralPath $etl).Hash)"
