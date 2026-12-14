Write-Host "=== 1. Present USB / URS / HID / Mouse / Disk ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or
    $_.InstanceId -like 'URS\*' -or
    $_.InstanceId -like '*QCOM0597*' -or
    $_.Class -in @('Mouse', 'USB', 'USBDevice')
} | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize

Write-Host "=== 2. Any USB devices with Problem != 0 ==="
Get-PnpDevice | Where-Object { ($_.InstanceId -like 'USB\*' -or $_.InstanceId -like 'URS\*') -and $_.Status -ne 'Unknown' } | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize

Write-Host "=== 3. Battery status ==="
Get-CimInstance Win32_Battery | Select-Object Name, BatteryStatus, EstimatedChargeRemaining | Format-Table -AutoSize
