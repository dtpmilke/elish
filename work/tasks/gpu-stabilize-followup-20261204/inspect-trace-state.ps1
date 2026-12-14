$ErrorActionPreference='Continue'
Write-Host 'WPR:'
wpr.exe -status
Write-Host 'LOGMAN GPU:'
logman.exe query -ets | Select-String -Pattern 'GPU|WPR|D3D|Present'
