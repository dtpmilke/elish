$p = Get-CimInstance Win32_Process -Filter "ProcessId = 11320"
Write-Host "PID 11320 Command line:"
Write-Host $p.CommandLine
