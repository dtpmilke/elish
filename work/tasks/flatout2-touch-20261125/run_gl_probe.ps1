$ErrorActionPreference = 'Stop'
$taskName = 'elish_gl_probe'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\pkg\probe_gl_caps.ps1'
Register-ScheduledTask -TaskName $taskName -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Start-Sleep -Seconds 4
Get-Content 'C:\elish\gfx_caps.txt' -ErrorAction SilentlyContinue
