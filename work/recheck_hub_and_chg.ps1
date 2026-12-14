Write-Host "=== 1. Restart USB Root Hub 3.0 now that QSCRATCH VBUS override is cleared ==="
& pnputil /restart-device "USB\ROOT_HUB30\4&39CC6B5E&0&0" 2>&1 | ForEach-Object { Write-Host $_ }
Start-Sleep -Seconds 4

Write-Host "=== 2. Check USB Root Hub Ports ==="
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\probe_usbhub.ps1 2>&1

Write-Host "=== 3. Check ALL present USB / Mouse / HID devices ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or $_.Class -eq 'Mouse' -or ($_.Class -eq 'HIDClass' -and $_.InstanceId -like 'HID\VID_*')
} | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize

Write-Host "=== 4. Check Battery / Charge status ==="
Get-CimInstance Win32_Battery | Select-Object Name, BatteryStatus, EstimatedChargeRemaining, DesignVoltage | Format-Table -AutoSize
if (Test-Path C:\Windows\elishbat.log) { Get-Content C:\Windows\elishbat.log -Tail 8 }
