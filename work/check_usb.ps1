Write-Host "=== USB Controllers & Hubs ==="
Get-PnpDevice | Where-Object { 
    $_.Class -eq 'USB' -or 
    $_.Class -eq 'USBDevice' -or 
    $_.FriendlyName -like '*USB*' -or
    $_.InstanceId -like '*QCOM0597*'
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize

Write-Host "=== Display & Monitor Devices ==="
Get-PnpDevice | Where-Object { 
    $_.Class -eq 'Display' -or 
    $_.Class -eq 'Monitor' 
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize

Write-Host "=== UcmCx / Type-C Connectors ==="
Get-PnpDevice | Where-Object { 
    $_.Class -eq 'UCM' -or 
    $_.FriendlyName -like '*Type-C*' -or
    $_.FriendlyName -like '*Connector*'
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize
