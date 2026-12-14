Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'USB|VID_18D1|VID_05C6|QCOM' } | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
Test-Connection 192.0.2.1 -Count 1 -Quiet
