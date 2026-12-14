$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
$rows = @(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | Where-Object { $_.ExecutablePath -eq $game })
foreach ($row in $rows) { Stop-Process -Id ([int]$row.ProcessId) -Force }
'NFSU_LOOP_STOPPED COUNT=' + $rows.Count
