Write-Host "=== 1. Battery Charge Rate (mW) ==="
Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus -EA SilentlyContinue | Select-Object PowerOnline, Charging, Voltage, ChargeRate, DischargeRate, RemainingCapacity | Format-List

Write-Host "=== 2. USB Root Hub Ports right now ==="
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\probe_usbhub.ps1 2>&1

Write-Host "=== 3. Check USBXHCI Event/Interrupts in Device Manager ==="
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\*' -or $_.InstanceId -like 'URS\*' } | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize
