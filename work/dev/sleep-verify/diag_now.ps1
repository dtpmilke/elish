$ErrorActionPreference = 'Continue'
Write-Host "=== NON-OK PNP ==="
Get-PnpDevice | Where-Object { $_.Status -ne 'OK' } | Select-Object Status, Problem, InstanceId, FriendlyName | Format-Table -AutoSize | Out-String | Write-Host
Write-Host "=== SERVICES ==="
sc.exe query elishbl
sc.exe query elishpep
sc.exe query elishepss
sc.exe query elishtsens
Write-Host "=== HASHES ==="
Get-FileHash C:\Windows\System32\drivers\elishbl.sys -EA SilentlyContinue | Select-Object Algorithm, Hash | Format-List
Write-Host "=== BRIGHTNESS TASK ==="
cmd /c "schtasks /Query /TN \elish-brightness-sync /FO LIST 2>&1"
