powercfg /change monitor-timeout-ac 0
powercfg /change monitor-timeout-dc 0
powercfg /change standby-timeout-ac 0
powercfg /change standby-timeout-dc 0

$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\wake_cap.ps1'
Register-ScheduledTask -TaskName 'wake_cap' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'wake_cap'
Start-Sleep -Seconds 2
Unregister-ScheduledTask -TaskName 'wake_cap' -Confirm:$false -EA SilentlyContinue
