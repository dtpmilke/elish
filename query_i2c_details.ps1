$i2c_devs = Get-PnpDevice | Where-Object { $_.InstanceId -like "ACPI\QCOM2511\*" }
foreach ($d in $i2c_devs) {
    Write-Host "Device: $($d.InstanceId) - $($d.FriendlyName)"
    $props = Get-PnpDeviceProperty -InstanceId $d.InstanceId
    $props | Where-Object { $_.KeyName -match "LocationPaths|BiosDeviceName|HardwareId|CompatibleId" } | Format-Table KeyName, Data -AutoSize
}
