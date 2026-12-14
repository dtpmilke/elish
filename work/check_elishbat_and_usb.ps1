Write-Host "=== 1. elishbat.sys & Registry Parameters ==="
Get-Item C:\Windows\System32\drivers\elishbat.sys -EA SilentlyContinue | Select-Object Length, LastWriteTime
Get-FileHash -Algorithm SHA1 C:\Windows\System32\drivers\elishbat.sys -EA SilentlyContinue
reg query "HKLM\SYSTEM\CurrentControlSet\Services\elishbat" /s 2>&1

Write-Host "=== 2. Restart USB Root Hub after UTMI_CLK and check ==="
& pnputil /restart-device "USB\ROOT_HUB30\4&39CC6B5E&0&0" 2>&1 | Out-Null
Start-Sleep -Seconds 3
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\probe_usbhub.ps1 2>&1
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\*' -or $_.Class -eq 'Mouse' } | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize
