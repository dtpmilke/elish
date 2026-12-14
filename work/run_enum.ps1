$taskCmd = 'powershell.exe -ExecutionPolicy Bypass -File C:\elish\enum_windows.ps1 > C:\elish\enum_out.txt 2>&1'
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c $taskCmd"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'enum_win' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'enum_win'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'enum_win' -Confirm:$false -ErrorAction SilentlyContinue 2>$null

# Also capture screenshot
powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
