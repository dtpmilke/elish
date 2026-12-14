param([Parameter(Mandatory)][ValidateSet('A','B','R')][string]$Phase)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$etl = Join-Path $PSScriptRoot "$Phase.etl"
if (Test-Path -LiteralPath $etl) { throw "Existing trace: $etl" }
$status = wpr.exe -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'WPR state is not idle' }
$newNotepad = @(Get-Process notepad -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
wpr.exe -start CPU -start DesktopComposition
if ($LASTEXITCODE -ne 0) { throw 'Could not start WPR' }
try {
    "TRACE_START=$([DateTimeOffset]::Now.ToString('o'))"
    try { & (Join-Path $PSScriptRoot 'focus-probe.ps1') } catch { "FOCUS_PROBE_ERROR=$($_.Exception.Message)" }
    "IDLE_START=$([DateTimeOffset]::Now.ToString('o'))"
    Start-Sleep -Seconds 60
    "IDLE_END=$([DateTimeOffset]::Now.ToString('o'))"
} finally {
    wpr.exe -stop $etl "elish single DWORD System Cache phase $Phase"
    if ($LASTEXITCODE -ne 0) { throw 'WPR stop failed' }
}
"ETL_SHA256=$((Get-FileHash -LiteralPath $etl).Hash)"
foreach ($process in @(Get-Process notepad -ErrorAction SilentlyContinue | Where-Object Id -notin $newNotepad)) {
    "PROBE_NOTEPAD PID=$($process.Id) TITLE=$($process.MainWindowTitle)"
}
