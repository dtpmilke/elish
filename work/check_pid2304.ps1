Get-CimInstance Win32_Process -Filter "ProcessId=2304" | Select-Object ProcessId, CommandLine
