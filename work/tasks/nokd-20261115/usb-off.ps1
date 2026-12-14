# usb-off.ps1 — на загрузку БЕЗ kd выключить USB-стек: QCOM0597 disable + elishusb Start=4. Откат: usb-off.ps1 -Undo
param([switch]$Undo)
$id = 'ACPI\QCOM0597\0'; $k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishusb'
"BEFORE elishusb Start=" + (Get-ItemProperty $k).Start
Get-PnpDevice -InstanceId $id | Format-Table -AutoSize Status, Problem, InstanceId
if ($Undo) { pnputil /enable-device $id; Set-ItemProperty $k -Name Start -Value 1 -Type DWord }
else { pnputil /disable-device $id; Set-ItemProperty $k -Name Start -Value 4 -Type DWord }
"AFTER elishusb Start=" + (Get-ItemProperty $k).Start
Get-PnpDevice -InstanceId $id | Format-Table -AutoSize Status, Problem, InstanceId
$cf = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Enum\$id").ConfigFlags; "ConfigFlags=$cf"
