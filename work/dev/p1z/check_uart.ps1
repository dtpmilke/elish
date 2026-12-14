$dev = Get-PnpDevice | Where-Object { $_.InstanceId -like "*QCOM2518*" }
$dev | Select-Object FriendlyName, InstanceId, Status, Problem | Format-List
