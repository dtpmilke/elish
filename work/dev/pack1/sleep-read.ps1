'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime + '  now: ' + (Get-Date -Format T)
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
'OneShot=' + $p.OneShot + ' Guard=' + $p.Guard + ' Err=' + $p.Sleep_Err + ' Valid=' + $p.Sleep_Valid + ' T=' + [DateTime]::FromFileTimeUtc([int64]$p.Sleep_T).ToLocalTime().ToString('T')
($p.PSObject.Properties | Where-Object { $_.Name -match '^Sleep_(aosd|cxsd|ddr|apss)' } | Sort-Object Name | ForEach-Object { '{0}={1}' -f $_.Name, $_.Value }) -join '  '
$e = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat; "Chg: icl=$($e.ChgCtlIcl) type=$($e.ChgCtlType) err=$($e.ChgCtlErr)"
$b = Get-WmiObject Win32_Battery; "pct=$($b.EstimatedChargeRemaining) status=$($b.BatteryStatus)"
