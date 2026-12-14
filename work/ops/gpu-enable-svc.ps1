$ErrorActionPreference = 'Continue'
$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -Name Start -Value 3
'Svc.Start=' + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -Name Start).Start
$k = "HKLM:\SYSTEM\CurrentControlSet\Enum\$id"
$p = Get-ItemProperty $k -ErrorAction SilentlyContinue
'StartOverride=' + $p.StartOverride
if ($p.StartOverride) { Remove-ItemProperty $k -Name StartOverride -ErrorAction Continue; 'override removed' }
