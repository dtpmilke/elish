Get-PnpDevice | Where-Object { $_.Class -match 'Sensor' -or $_.FriendlyName -match 'Sensor|Accel|Gyro|Orient' } | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
