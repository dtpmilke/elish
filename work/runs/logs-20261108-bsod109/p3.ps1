[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$d='C:\elish-pc\work\runs\logs-20261108-bsod109'
$ev = Get-WinEvent -Path "$d\System.evtx" -ErrorAction SilentlyContinue | Where-Object { $_.Id -eq 41 -and $_.TimeCreated -gt [datetime]'2026-11-07 20:00' } | Sort-Object TimeCreated
"== Kernel-Power 41 (BugcheckCode, P1..P4)"
foreach($e in $ev){ $x=[xml]$e.ToXml(); $h=@{}; foreach($n in $x.Event.EventData.Data){ $h[$n.Name]=$n.'#text' }; '{0:yyyy-MM-dd HH:mm:ss} Bugcheck={1} P1={2} P2={3} P3={4} P4={5} PowerButton={6}' -f $e.TimeCreated,$h['BugcheckCode'],$h['BugcheckParameter1'],$h['BugcheckParameter2'],$h['BugcheckParameter3'],$h['BugcheckParameter4'],$h['PowerButtonTimestamp'] }
$pn = Get-WinEvent -Path "$d\PnP-DeviceMgmt.evtx" -ErrorAction SilentlyContinue | Where-Object { $_.TimeCreated -gt [datetime]'2026-11-08 00:05' } | Sort-Object TimeCreated
"== PnP DeviceManagement since 00:05: " + $pn.Count
$pn | Group-Object Id | Select-Object Count,Name | Format-Table -Auto | Out-String
$pn | Where-Object { $_.Id -in 400,410,411,420,430,441,442 } | Select-Object -First 40 | ForEach-Object { $x=[xml]$_.ToXml(); $dn=($x.Event.EventData.Data | Where-Object Name -in 'DeviceInstanceId','DeviceId' | Select-Object -First 1).'#text'; '{0:HH:mm:ss} id={1} {2}' -f $_.TimeCreated,$_.Id,$dn }
