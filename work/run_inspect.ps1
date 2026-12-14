$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\elish\inspect_slider.ps1'
Register-ScheduledTask -TaskName 'elish-inspect' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-inspect'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'elish-inspect' -Confirm:$false -ErrorAction SilentlyContinue
