[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$d='C:\elish-pc\work\runs\logs-20261108-bsod109'
$ev = Get-WinEvent -Path "$d\Microsoft-Windows-Kernel-PnP%4Configuration.evtx" -ErrorAction SilentlyContinue | Where-Object { $_.TimeCreated -gt [datetime]'2026-11-07 22:30' } | Sort-Object TimeCreated
"config events: " + $ev.Count
$ev | Group-Object Id | Select-Object Count,Name | Format-Table -Auto | Out-String
# boot boundaries from System log (6005)
$sys = Get-WinEvent -Path "$d\System.evtx" -ErrorAction SilentlyContinue | Where-Object { $_.Id -eq 6005 -and $_.TimeCreated -gt [datetime]'2026-11-07 22:30' } | Sort-Object TimeCreated
"boots: " + (($sys | ForEach-Object { $_.TimeCreated.ToString('HH:mm:ss') }) -join ', ')
# failed device starts: ids 411 (start failed), 219 (driver failed to load)
$fail = $ev | Where-Object { $_.Id -in 411,219,410 }
foreach($e in $fail){
  $x=[xml]$e.ToXml(); $h=@{}; foreach($n in $x.Event.EventData.Data){ $h[$n.Name]=$n.'#text' }
  '{0:MM-dd HH:mm:ss} id={1} dev={2} svc={3} status={4}' -f $e.TimeCreated,$e.Id,$h['DeviceInstanceId'],$h['ServiceName'],$h['Status']
}
