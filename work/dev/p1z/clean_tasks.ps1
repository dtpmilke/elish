Stop-Process -Id 2168, 4820, 6340 -Force -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName elish-itask -Confirm:$false -ErrorAction SilentlyContinue
Write-Output "Cleaned up stale tasks"
