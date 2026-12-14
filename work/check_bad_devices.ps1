Get-PnpDevice | Where-Object { $_.Status -ne 'OK' -and $_.Status -ne 'Unknown' } | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
