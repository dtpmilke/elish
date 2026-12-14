$devs = Get-PnpDevice | Where-Object { $_.FriendlyName -like "*I2C*" -or $_.InstanceId -like "*I2C*" -or $_.HardwareID -match "QCOM24|QCOM25" }
$devs | Where-Object { $_.FriendlyName -like "*I2C*" -or $_.InstanceId -like "*I2C*" } | Format-Table Status, InstanceId, FriendlyName, Class -AutoSize
