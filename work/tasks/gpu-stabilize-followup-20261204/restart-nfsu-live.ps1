$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Unexpected host or account' }
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
$p = @(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | Where-Object { $_.ExecutablePath -eq $game })
foreach ($row in $p) { Stop-Process -Id ([int]$row.ProcessId) -Force }
Start-Sleep -Milliseconds 800
if (Get-Process Speed -ErrorAction SilentlyContinue) { throw 'Old Speed.exe still running' }
$console = @(Get-Process explorer | Where-Object SessionId -ne 0 | Select-Object -ExpandProperty SessionId -Unique)
if ($console.Count -ne 1) { throw 'Interactive Windows session not identified' }
$tag = 'elish-nfsu-live-' + [Guid]::NewGuid().ToString('N')
$action = New-ScheduledTaskAction -Execute $game -WorkingDirectory (Split-Path -Parent $game)
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
Start-ScheduledTask -TaskName $tag
for ($i=0; $i -lt 30; $i++) {
    $started = @(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | Where-Object { $_.SessionId -eq $console[0] -and $_.ExecutablePath -eq $game })
    if ($started) { break }
    Start-Sleep -Milliseconds 500
}
if (!$started) { throw 'NFSU process did not start' }
'NFSU_PID=' + $started[0].ProcessId
'NFSU_TASK=' + $tag
