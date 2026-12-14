# itask.ps1 -Script <имя.ps1 из C:\elish\gpu> - запускает скрипт в ИНТЕРАКТИВНОЙ сессии вошедшего пользователя (одноразовая задача планировщика)
param([Parameter(Mandatory = $true)][string]$Script)
$tn = 'elish-itask'
$u = (Get-CimInstance Win32_ComputerSystem).UserName
if (-not $u) { $u = 'user' }
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ("-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\elish\gpu\" + $Script)
$pr = New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Highest
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
'itask started ' + $Script + ' as ' + $u + ' ' + (Get-Date -f s)
