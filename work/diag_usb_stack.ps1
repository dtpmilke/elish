$ErrorActionPreference = 'Continue'
foreach ($id in @('ACPI\QCOM0597\0', 'ACPI\QCOM257D\2&DABA3FF&0', 'ACPI\QCOM2582\2&DABA3FF&0')) {
    Write-Host "================ $id ================"
    $d = Get-PnpDevice -InstanceId $id -EA SilentlyContinue
    $d | Format-List FriendlyName, Status, Problem, Service, Class
    Get-PnpDeviceProperty -InstanceId $id -KeyName @(
        'DEVPKEY_Device_DriverVersion',
        'DEVPKEY_Device_DriverInfPath',
        'DEVPKEY_Device_DriverInfSection',
        'DEVPKEY_Device_PDOName',
        'DEVPKEY_Device_PowerData',
        'DEVPKEY_Device_DevNodeStatus',
        'DEVPKEY_Device_Children',
        'DEVPKEY_Device_BusRelations',
        'DEVPKEY_Device_PowerRelations'
    ) -EA SilentlyContinue | Where-Object { $_.Data } | Format-Table KeyName, Data -AutoSize
}

Write-Host "================ Registry Parameters ================"
foreach ($p in @(
    'HKLM\SYSTEM\CurrentControlSet\Services\qcpmictcc',
    'HKLM\SYSTEM\CurrentControlSet\Services\qcusbctcpm',
    'HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM257D\2&DABA3FF&0\Device Parameters',
    'HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2582\2&DABA3FF&0\Device Parameters',
    'HKLM\SYSTEM\CurrentControlSet\Services\elishusb'
)) {
    Write-Host "--- $p ---"
    reg query $p /s 2>&1 | Select-Object -First 25
}

Write-Host "================ UCM / URS / USB Devices (All) ================"
Get-PnpDevice | Where-Object {
    $_.InstanceId -like 'URS\*' -or
    $_.Class -eq 'UCM' -or
    $_.FriendlyName -like '*Type-C*' -or
    $_.FriendlyName -like '*UCM*' -or
    $_.FriendlyName -like '*xHCI*'
} | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize
