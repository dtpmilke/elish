$ErrorActionPreference='Stop'
$game='C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
$ps=@(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | Where-Object ExecutablePath -eq $game)
foreach($p in $ps){Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue}
Get-ScheduledTask -TaskName 'elish-nfsu-live-*' -ErrorAction SilentlyContinue | ForEach-Object {
  Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false -ErrorAction SilentlyContinue
}
if(@(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'").Count -eq 0){'NFSU_STOPPED'}else{'NFSU_STILL_RUNNING'}
