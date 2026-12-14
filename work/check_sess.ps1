Write-Host "=== Sessions ==="
quser 2>&1
Write-Host "=== Non-Ready Scheduled Tasks ==="
Get-ScheduledTask | Where-Object { $_.State -ne 'Ready' -and $_.State -ne 'Disabled' } | Format-Table TaskName, State -AutoSize
Write-Host "=== LogonUI / LockApp ==="
Get-Process LogonUI, LockApp -EA SilentlyContinue | Format-Table ProcessName, Id -AutoSize
Write-Host "=== Power / Display state ==="
powercfg /requests 2>&1
