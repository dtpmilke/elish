Write-Host "=== Present USB / URS / HID / Disk devices ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'URS\*' -or
    $_.InstanceId -like 'USB\*' -or
    $_.InstanceId -like '*QCOM0597*' -or
    $_.InstanceId -like '*QCOM257D*' -or
    $_.InstanceId -like '*QCOM2582*' -or
    ($_.Class -in @('USB','USBDevice','USBFunctionController','Mouse','Keyboard','HIDClass') -and $_.InstanceId -notlike 'ROOT\NVTBB*' -and $_.InstanceId -notlike 'HID\NVTBB*' -and $_.InstanceId -notlike 'HID\CONVERTEDDEVICE*' -and $_.InstanceId -notlike 'HID\ACPI*' -and $_.InstanceId -notlike 'ACPI\ACPI0011*' -and $_.InstanceId -notlike 'ACPI\QCOM256D*')
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize

Write-Host "=== Recent USB/UCM/URS System events (last 5m) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 40 -EA SilentlyContinue |
    Where-Object { $_.ProviderName -match 'USB|URS|UCM|qcusb|qcpmic|Kernel-PnP' } |
    Select-Object -First 10 |
    ForEach-Object { Write-Host "$($_.TimeCreated) [$($_.ProviderName) #$($_.Id)] $($_.Message.Substring(0,[Math]::Min(220,$_.Message.Length)))" }
