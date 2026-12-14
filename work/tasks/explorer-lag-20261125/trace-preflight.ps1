$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
"NOW=$((Get-Date).ToString('o'))"
Get-Process -Name notepad,explorer,dwm,AutoRun -ErrorAction SilentlyContinue |
    Select-Object ProcessName,Id,SessionId | Format-Table -AutoSize
$wpr = Get-Command wpr.exe -ErrorAction SilentlyContinue
if (-not $wpr) { 'WPR_UNAVAILABLE'; exit }
& $wpr.Source -status
& $wpr.Source -profiles | Select-Object -First 35
