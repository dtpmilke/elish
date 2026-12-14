$ErrorActionPreference = 'SilentlyContinue'
$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$d = Get-PnpDevice -InstanceId $id
$pc = (Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_ProblemCode').Data
$ps = (Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_ProblemStatus').Data
$drv = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
(Get-Date -Format 'HH:mm:ss') + ' GPU0=' + $d.Status + ' Problem=' + $d.Problem + ' code=' + $pc + ' pstatus=' + $ps + ' | QCDX driver State=' + $drv.State + ' Start=' + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX').Start
Get-CimInstance Win32_VideoController | ForEach-Object { '  VC: ' + $_.Name + ' status=' + $_.Status + ' err=' + $_.ConfigManagerErrorCode + ' res=' + $_.CurrentHorizontalResolution + 'x' + $_.CurrentVerticalResolution }
