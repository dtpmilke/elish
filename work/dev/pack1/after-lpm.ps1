$ErrorActionPreference = 'Continue'
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime + ' now ' + (Get-Date -Format T)
Get-WinEvent -FilterHashtable @{LogName='System'; Id=506,507; StartTime=(Get-Date).AddMinutes(-40)} -ErrorAction SilentlyContinue | Select-Object TimeCreated,Id | Format-Table -AutoSize | Out-String
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
'Sleep_T=' + [DateTime]::FromFileTimeUtc([int64]$p.Sleep_T).ToLocalTime().ToString('T') + ' aosd=' + $p.Sleep_aosd_Count + ' cxsd=' + $p.Sleep_cxsd_Count + ' ddr=' + $p.Sleep_ddr_Count + ' apss=' + $p.Sleep_apss_Valid
$q = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters; "svc qcpep: LPIPEP=$($q.EnableACPILPIPEP) SysLPM_dis=$($q.DisableSystemLPM)"
$d = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2519\2&daba3ff&0\Device Parameters\Parameters'; "dev qcpep: LPIPEP=$($d.EnableACPILPIPEP) SysLPM_dis=$($d.DisableSystemLPM)"
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-Processor-Power'; StartTime=(Get-Date).AddMinutes(-60)} -MaxEvents 6 -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2}' -f $_.TimeCreated.ToString('T'), $_.Id, ($_.Message -split "`n")[0] }
