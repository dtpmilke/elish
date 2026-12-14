$b = Get-WmiObject Win32_Battery; "pct=$($b.EstimatedChargeRemaining) batteryStatus=$($b.BatteryStatus) (1=разряд, 2=AC)"
$e = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat; "chg: type=$($e.ChgCtlType) icl=$($e.ChgCtlIcl) err=$($e.ChgCtlErr)"
'debugger: ' + ((cmd /c 'bcdedit /enum {current} 2>&1') -match 'debug')
(cmd /c 'bcdedit /enum {current} 2>&1') | Select-Object -First 12
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
logman query -ets 2>&1 | Select-String qcpep
