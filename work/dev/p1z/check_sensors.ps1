$ErrorActionPreference = 'Continue'
Write-Output "=== SENSOR / SENSOR CORE DEVICES ==="
Get-PnpDevice | Where-Object { $_.Class -match 'Sensor' -or $_.FriendlyName -match 'Sensor|Orientation|Accelerometer|ALS|Light|Gyro' } | Select-Object Class, FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== QUALCOMM SENSOR DRIVERS ==="
Get-CimInstance Win32_SystemDriver | Where-Object { $_.Name -match 'sensor|slpi|adsp|ssc' } | Select-Object Name, State, Status | Format-Table -AutoSize
