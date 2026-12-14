$ErrorActionPreference = 'Continue'
$prmKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 1 -Type DWord
Write-Host "Set RoleSwitchMode = 1, restarting ACPI\QCOM0597\0 (elishusb is DISABLED)..."
& pnputil /restart-device "ACPI\QCOM0597\0" 2>&1 | ForEach-Object { Write-Host $_ }
Write-Host "PNPUTIL EXIT: $LASTEXITCODE"

# Immediately restore RoleSwitchMode=3 in registry as safety net for next reboot (does not affect running device)
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 3 -Type DWord

Start-Sleep -Seconds 4
Write-Host "=== Present USB / URS / Mouse / HID devices ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'URS\*' -or
    $_.InstanceId -like 'USB\*' -or
    $_.InstanceId -like '*QCOM0597*' -or
    $_.Class -eq 'Mouse' -or
    ($_.Class -in @('USB','USBDevice','HIDClass') -and $_.InstanceId -notlike 'ROOT\NVTBB*' -and $_.InstanceId -notlike 'HID\NVTBB*' -and $_.InstanceId -notlike 'HID\CONVERTEDDEVICE*' -and $_.InstanceId -notlike 'HID\ACPI*' -and $_.InstanceId -notlike 'ACPI\*' -and $_.InstanceId -notlike 'BUTTONCONVERTER\*')
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize
