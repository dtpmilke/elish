$tn = 'elish-itask'
$u = 'user'
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c shutdown /r /f /t 0'
$pr = New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Highest
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
Write-Output "Started shutdown task in interactive session 1"
