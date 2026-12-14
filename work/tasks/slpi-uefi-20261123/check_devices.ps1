Get-PnpDevice | Where-Object { $_.InstanceId -match '2521' } | Format-Table InstanceId, Status, Class, FriendlyName
Get-PnpDevice | Where-Object { $_.InstanceId -match '2560' } | Format-Table InstanceId, Status, Class, FriendlyName
Get-PnpDevice | Where-Object { $_.InstanceId -match '256C|259F' } | Format-Table InstanceId, Status, Class, FriendlyName
