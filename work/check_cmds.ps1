Get-CimInstance Win32_Process -Filter "Name='cmd.exe' OR Name='WindowsTerminal.exe' OR Name='conhost.exe'" | Select-Object ProcessId, Name, CommandLine | Format-Table -AutoSize
Get-Process | Where-Object { $_.MainWindowTitle } | Select-Object Id, ProcessName, MainWindowTitle | Format-Table -AutoSize
