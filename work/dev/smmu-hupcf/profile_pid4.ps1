'=== SYSTEM (PID 4) TOP CPU THREADS ==='
$p = Get-Process -Id 4
$p.Threads | Sort-Object TotalProcessorTime -Descending | Select-Object -First 10 Id, ThreadState, WaitReason, @{N='CPU_s';E={[math]::Round($_.TotalProcessorTime.TotalSeconds,2)}}, @{N='StartAddr';E={'0x' + $_.StartAddress.ToString('X')}} | Format-Table -AutoSize
'=== LOADED ELISH/QCOM DRIVERS ==='
Get-CimInstance Win32_SystemDriver | Where-Object { $_.State -eq 'Running' -and ($_.Name -match 'elish|nvt|qc') } | Select-Object Name, StartMode, PathName | Format-Table -AutoSize
