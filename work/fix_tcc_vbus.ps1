$ErrorActionPreference = 'Continue'

# 1. Check current USB Root Hub ports & status
Write-Host "=== 1. USB Devices right now ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'URS\*' -or $_.InstanceId -like 'USB\*' -or $_.InstanceId -like '*QCOM0597*'
} | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize

# 2. Check UcmCx / UcmTcpciCx / qcpmictcc / qcusbctcpm services & dependencies
Write-Host "=== 2. Check Type-C / UCM / PMIC services ==="
Get-Service qcpmic, qcspmi, qcpmgpio, qcpmictcc, qcusbctcpm, UcmCx0101, UcmTcpciCx0101, UrsCx01000, urssynopsys, USBXHCI -EA SilentlyContinue | Format-Table Name, Status, StartType -AutoSize

# 3. Check VendorValues & DeviceConfig on QCOM2582 and test updating DeviceCap1/StdOutCap + restarting QCOM2582 & QCOM257D
$tccBase = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2582\2&DABA3FF&0\Device Parameters"
$vv = "$tccBase\VendorValues"
$dc = "$tccBase\DeviceConfig"
Write-Host "=== 3. Updating QCOM2582 VendorValues (DeviceCap1/2, StdOutCap, VendorId) ==="
Set-ItemProperty -Path $vv -Name "VendorId"       -Value 0x05C6 -Type DWord
Set-ItemProperty -Path $vv -Name "ProductId"      -Value 0x9025 -Type DWord
Set-ItemProperty -Path $vv -Name "DeviceId"       -Value 0x0001 -Type DWord
Set-ItemProperty -Path $vv -Name "TypeCRevision"  -Value 0x13   -Type DWord
Set-ItemProperty -Path $vv -Name "PDVersion"      -Value 0x3020 -Type DWord
Set-ItemProperty -Path $vv -Name "PDInterfaceRev" -Value 0x1010 -Type DWord
Set-ItemProperty -Path $vv -Name "DeviceCap1"     -Value 0x61BD -Type DWord
Set-ItemProperty -Path $vv -Name "DeviceCap2"     -Value 0x3    -Type DWord
Set-ItemProperty -Path $vv -Name "StdInCap"       -Value 0      -Type DWord
Set-ItemProperty -Path $vv -Name "StdOutCap"      -Value 0x7F   -Type DWord

Write-Host "Restarting ACPI\QCOM2582\2&DABA3FF&0 and ACPI\QCOM257D\2&DABA3FF&0..."
& pnputil /restart-device "ACPI\QCOM2582\2&DABA3FF&0" 2>&1 | ForEach-Object { Write-Host $_ }
Start-Sleep -Seconds 2
& pnputil /restart-device "ACPI\QCOM257D\2&DABA3FF&0" 2>&1 | ForEach-Object { Write-Host $_ }
Start-Sleep -Seconds 3

Write-Host "=== 4. Check UCM DeviceClass & USB devices after restart ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Control\DeviceClasses\{e6f1aa1c-7f3b-4473-b2e8-c97d8ac71d53}" /s 2>&1 | Select-Object -First 15
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or $_.Class -eq 'Mouse' -or $_.InstanceId -like '*QCOM257D*' -or $_.InstanceId -like '*QCOM2582*'
} | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize
