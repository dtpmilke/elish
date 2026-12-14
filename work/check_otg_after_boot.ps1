Write-Host "=== RoleSwitchMode ==="
Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters" -EA SilentlyContinue | Format-List FirmwareIdentified, RoleSwitchMode

Write-Host "=== USB / URS / Type-C PnP Devices ==="
Get-PnpDevice | Where-Object {
    $_.InstanceId -like '*QCOM0597*' -or
    $_.InstanceId -like '*QCOM257D*' -or
    $_.InstanceId -like '*QCOM2582*' -or
    ($_.Status -eq 'OK' -and ($_.Class -in @('USB','USBDevice','USBFunctionController') -or $_.InstanceId -like 'USB\*'))
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize

Write-Host "=== DirectPlay feature ==="
(Get-WindowsOptionalFeature -Online -FeatureName DirectPlay -EA SilentlyContinue).State
