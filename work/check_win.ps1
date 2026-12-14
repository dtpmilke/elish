Get-Process | Where-Object { $_.MainWindowTitle -ne '' } | Format-Table Id, ProcessName, MainWindowTitle -AutoSize
