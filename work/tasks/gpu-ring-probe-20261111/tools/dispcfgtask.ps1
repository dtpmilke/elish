# dispcfgtask.ps1 - запускает dispcfg.ps1 в интерактивной сессии вошедшего пользователя (одноразовая задача планировщика)
$tn = 'elish-dispcfg'
$u = (Get-CimInstance Win32_ComputerSystem).UserName
if (-not $u) { $u = 'user' }
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\dispcfg.ps1'
$pr = New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Highest
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
'dispcfg task started as ' + $u + ' ' + (Get-Date -f s)
