$ErrorActionPreference = 'Continue'
$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
"before: " + (Get-PnpDevice -InstanceId $id).Status
Disable-PnpDevice -InstanceId $id -Confirm:$false
Start-Sleep -Seconds 3
"after-disable: " + (Get-PnpDevice -InstanceId $id).Status
Enable-PnpDevice -InstanceId $id -Confirm:$false
Start-Sleep -Seconds 8
"after-enable: " + (Get-PnpDevice -InstanceId $id).Status
"driver: " + (Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'").State
