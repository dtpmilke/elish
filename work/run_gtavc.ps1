taskkill /F /IM gta-vc.exe 2>$null

$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c "C:\Games\GTAVC\GTA Vice City\play.cmd"'
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'run_gtavc' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'run_gtavc'

Start-Sleep -Seconds 8

powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
