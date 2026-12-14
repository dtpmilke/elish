$ErrorActionPreference = 'Stop'
$taskName = 'elish_fo2_exp3'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\pkg\exp3_d3d9ex.ps1'
Register-ScheduledTask -TaskName $taskName -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Output "Started $taskName"
