Write-Host "=== 1. URS0 HOST Registry ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Enum\URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST" /s 2>&1 | Select-Object -First 40

Write-Host "=== 2. URS0 FUNCTION Registry ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Enum\URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&FUNCTION" /s 2>&1 | Select-Object -First 25

Write-Host "=== 3. Check USBXHCI service & parameters ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Services\USBXHCI" /s 2>&1 | Select-Object -First 30

Write-Host "=== 4. Check C:\Windows\elishusb.log (last 20 lines) ==="
if (Test-Path C:\Windows\elishusb.log) { Get-Content C:\Windows\elishusb.log -Tail 20 } else { Write-Host "No elishusb.log" }

Write-Host "=== 5. Check Battery/Charger status right now ==="
Get-CimInstance Win32_Battery | Select-Object Name, BatteryStatus, EstimatedChargeRemaining | Format-Table -AutoSize
