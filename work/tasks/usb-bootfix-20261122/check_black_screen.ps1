Get-Process dwm, explorer -ErrorAction SilentlyContinue | Format-Table Id, ProcessName, Responding, CPU, WorkingSet64 -AutoSize
'---recent-events---'
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -ErrorAction SilentlyContinue | Select-Object -First 10 | Format-Table TimeCreated, Id, ProviderName, LevelDisplayName, Message -AutoSize -Wrap
