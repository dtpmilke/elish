$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$d = Get-PnpDevice -InstanceId $id
"t0 " + $d.Status + "|" + $d.Problem
Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Continue
Start-Sleep -Seconds 4
"dis " + (Get-PnpDevice -InstanceId $id).Status
sc.exe config QCDX start= demand | Out-String | ForEach-Object { $_.Trim() }
Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Continue
Start-Sleep -Seconds 10
$e = Get-PnpDevice -InstanceId $id
"en  " + $e.Status + "|" + $e.Problem + "|" + (Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'").State
