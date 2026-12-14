Get-CimInstance Win32_PerfFormattedData_PerfProc_Thread |
    Where-Object { $_.Name -like "System/*" -and $_.PercentProcessorTime -gt 0 } |
    Sort-Object PercentProcessorTime -Descending |
    Select-Object Name, IDThread, PercentProcessorTime, PercentPrivilegedTime |
    Format-Table -AutoSize
