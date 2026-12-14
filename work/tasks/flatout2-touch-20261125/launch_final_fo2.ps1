$ErrorActionPreference = 'Stop'
$taskName = 'elish_fo2_final'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\pkg\test_final_fo2.ps1'
Register-ScheduledTask -TaskName $taskName -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Output "Started $taskName"
