$ErrorActionPreference = 'Continue'

Write-Output "=== DISPLAY STATUS ==="
Get-PnpDevice -Class Display | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== HID / TOUCH DEVICES ==="
Get-PnpDevice -Class HIDClass | Where-Object { $_.FriendlyName -match 'Touch|Pen|Digitizer|I2C|HID' } | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== SENSOR DEVICES ==="
Get-PnpDevice -Class Sensor -ErrorAction SilentlyContinue | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== AUDIO ENDPOINTS ==="
Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== BATTERY / POWER ==="
Get-PnpDevice -Class Battery -ErrorAction SilentlyContinue | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
