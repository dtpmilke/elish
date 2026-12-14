$ErrorActionPreference = 'Continue'

Write-Output "=== PROBLEM DEVICES (Status != OK or Problem != CM_PROB_NONE) ==="
$bad = Get-PnpDevice | Where-Object { $_.Status -ne 'OK' -and $_.Problem -ne 'CM_PROB_NONE' -and $_.Problem -ne 'CM_PROB_PHANTOM' }
$bad | Select-Object Class, FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== DEVICES WITH NO DRIVER (CM_PROB_NOT_CONFIGURED / 28) ==="
Get-PnpDevice | Where-Object { $_.Problem -eq 'CM_PROB_NOT_CONFIGURED' -or $_.Problem -eq '28' } | Select-Object Class, FriendlyName, InstanceId | Format-Table -AutoSize

Write-Output "=== NETWORK ADAPTERS ==="
Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue | Select-Object Name, InterfaceDescription, Status, LinkSpeed | Format-Table -AutoSize

Write-Output "=== BLUETOOTH STATUS ==="
Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== AUDIO CONTROLLERS & ENDPOINTS ==="
Get-PnpDevice -Class Media, AudioEndpoint -ErrorAction SilentlyContinue | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Output "=== BATTERY STATUS ==="
Get-WmiObject -Class Win32_Battery -ErrorAction SilentlyContinue | Select-Object Name, EstimatedChargeRemaining, BatteryStatus, EstimatedRunTime | Format-Table -AutoSize
