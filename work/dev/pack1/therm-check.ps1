$ErrorActionPreference = 'Continue'
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime + '  now: ' + (Get-Date -Format T)
$s = 'HKLM:\SYSTEM\CurrentControlSet\Services'
'elishepss Start=' + (Get-ItemProperty "$s\elishepss").Start + ' status=' + (Get-Service elishepss -ErrorAction SilentlyContinue).Status
$t = Get-ItemProperty "$s\elishtsens"; 'tsens ThermCtl=' + $t.ThermCtl + ' Guard=' + $t.Guard + ' OneShot=' + $t.OneShot
$r = Get-ItemProperty "$s\elishtsens\Readings"
'Readings: Status=' + $r.Status + ' Tmax=' + $r.ThermTmax + ' Cap=' + $r.ThermCap + ' State=0x' + ('{0:X}' -f $r.ThermState) + ' Overrides=' + $r.ThermOverrides + ' Valid=' + $r.ValidMask
$e = Get-ItemProperty "$s\elishbat"; "chg: ctl=$($e.ChgCtl) force=$($e.ChgIclForce) icl=$($e.ChgCtlIcl) type=$($e.ChgCtlType) err=$($e.ChgCtlErr) guard=$($e.Guard)"
$b = Get-WmiObject Win32_Battery; "pct=$($b.EstimatedChargeRemaining) status=$($b.BatteryStatus)"
$a = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters'
($a.PSObject.Properties | Where-Object { $_.Name -match '^Dsp' } | ForEach-Object { '{0}={1}' -f $_.Name, $_.Value }) -join ' '
Get-Service elishbat,elishtsens,elishwav,nvtbb,elishsleepst,elishbl,qcpep | Format-Table Name,Status -AutoSize | Out-String
$sl = Get-ItemProperty "$s\elishsleepst"; "sleepst Err=$($sl.Sleep_Err) Valid=$($sl.Sleep_Valid) aosd=$($sl.Sleep_aosd_Count) cxsd=$($sl.Sleep_cxsd_Count) ddr=$($sl.Sleep_ddr_Count)"
Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2; StartTime=(Get-Date).AddMinutes(-10)} -MaxEvents 8 -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2}' -f $_.TimeCreated.ToString('T'), $_.ProviderName, ($_.Message -split "`n")[0] }
