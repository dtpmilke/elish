$devs = Get-PnpDevice | Where-Object { $_.InstanceId -like "ACPI\*" }
$devs | Select-Object Status, InstanceId, FriendlyName, Class | Export-Clixml C:\Users\user\acpi_devs.xml
Write-Host "Total ACPI devices: $($devs.Count)"
$devs | Where-Object { $_.InstanceId -match 'ELSH|QCOM251D|ADSP|AUD|I2C|SPB|2525|2537|252C' } | Format-Table Status, InstanceId, FriendlyName -AutoSize
