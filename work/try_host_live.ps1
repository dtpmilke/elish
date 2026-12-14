$ErrorActionPreference = 'Continue'
$prmKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 1 -Type DWord
Write-Host "Set RoleSwitchMode = 1, restarting ACPI\QCOM0597\0..."
& pnputil /restart-device "ACPI\QCOM0597\0" 2>&1 | ForEach-Object { Write-Host $_ }
Write-Host "PNPUTIL EXIT: $LASTEXITCODE"
Start-Sleep -Seconds 4

Write-Host "=== Present USB / URS / HID / Disk devices after restart ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'URS\*' -or
    $_.InstanceId -like 'USB\*' -or
    $_.InstanceId -like '*QCOM0597*' -or
    $_.InstanceId -like 'USBSTOR\*' -or
    ($_.Class -in @('USB','USBDevice','USBFunctionController','Mouse','Keyboard','HIDClass') -and $_.InstanceId -notlike 'ROOT\NVTBB*' -and $_.InstanceId -notlike 'HID\NVTBB*' -and $_.InstanceId -notlike 'HID\CONVERTEDDEVICE*' -and $_.InstanceId -notlike 'HID\ACPI*' -and $_.InstanceId -notlike 'ACPI\ACPI0011*' -and $_.InstanceId -notlike 'ACPI\QCOM256D*')
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize
