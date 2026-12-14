Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ForEach-Object { "{0}`t{1}" -f $_.ProcessId, $_.CommandLine }
