$r = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings
($r.PSObject.Properties | Where-Object { $_.Name -match '^Stage' } | ForEach-Object { '{0}={1}' -f $_.Name, $_.Value }) -join ' '
'sha1: ' + (Get-FileHash C:\Windows\System32\drivers\elishtsens.sys -Algorithm SHA1).Hash.Substring(0,8)
$e = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat; "chg: icl=$($e.ChgCtlIcl) type=$($e.ChgCtlType) err=$($e.ChgCtlErr)"
$b = Get-WmiObject Win32_Battery; "pct=$($b.EstimatedChargeRemaining) status=$($b.BatteryStatus)"
