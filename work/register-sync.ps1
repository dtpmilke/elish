$ErrorActionPreference = 'Stop'
$action = New-ScheduledTaskAction -Execute 'C:\elish\ElishBrightnessSync.exe'
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0
Register-ScheduledTask -TaskName 'elish-brightness-sync' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
Start-ScheduledTask -TaskName 'elish-brightness-sync'
Start-Sleep -Seconds 2
Get-Process ElishBrightnessSync -ErrorAction SilentlyContinue | Format-List Id, ProcessName, StartTime
