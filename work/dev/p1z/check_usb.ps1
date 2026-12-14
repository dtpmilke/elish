$dev = Get-PnpDevice | Where-Object { $_.InstanceId -like "*QCOM0597*" -or $_.Class -eq 'USB' }
$dev | Select-Object Class, FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
