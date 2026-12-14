Get-Process | Where-Object { $_.ProcessName -match "sync|bright|elish" } | Select-Object Id, ProcessName, Path | Format-Table -AutoSize
Get-ScheduledTask | Where-Object { $_.TaskName -match "sync|bright|elish" } | Select-Object TaskName, State | Format-Table -AutoSize
