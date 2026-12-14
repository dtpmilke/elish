# e1g-dev.ps1 — только чтение: какой драйвер/служба на GPU0 и загружен ли qcdx.
$d = Get-PnpDevice | ? { $_.InstanceId -like 'ACPI\QCOM253A\*' -or $_.InstanceId -like 'ACPI\VEN_QCOM&DEV_253A*' }
$d | ft InstanceId, Status, Problem, FriendlyName -AutoSize | Out-String -Width 300
foreach ($x in $d) {
  Get-PnpDeviceProperty -InstanceId $x.InstanceId DEVPKEY_Device_Service, DEVPKEY_Device_DriverInfPath, DEVPKEY_Device_DriverVersion, DEVPKEY_Device_DriverDate, DEVPKEY_Device_ConfigFlags, DEVPKEY_Device_LastArrivalDate -EA SilentlyContinue | ft KeyName, Data -AutoSize | Out-String -Width 300
}
Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX' or Name='BasicDisplay'" | ft Name, State, StartMode, PathName -AutoSize | Out-String -Width 300
Get-PnpDevice -Class Display | ft InstanceId, Status, FriendlyName -AutoSize | Out-String -Width 300
Get-Content C:\elish\gpu\log.txt -Tail 5
