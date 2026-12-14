$ErrorActionPreference = 'Continue'
$p = Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { Write-Output "FlatOut2 not running"; exit }
Write-Output "PID=$($p.Id) Responding=$($p.Responding) CPU=$($p.CPU) Title='$($p.MainWindowTitle)'"
if (Test-Path 'C:\elish\fo2_threads.exe') {
    Write-Output "=== Sample 1 ==="
    & C:\elish\fo2_threads.exe
    Start-Sleep -Seconds 2
    Write-Output "=== Sample 2 ==="
    & C:\elish\fo2_threads.exe
}
