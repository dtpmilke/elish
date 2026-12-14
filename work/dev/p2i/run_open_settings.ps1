$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\open_display_settings.ps1'
Register-ScheduledTask -TaskName 'elish-open-settings' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-open-settings'
Start-Sleep -Seconds 5
Unregister-ScheduledTask -TaskName 'elish-open-settings' -Confirm:$false -ErrorAction SilentlyContinue
