$out = @{}

# 1. nvtbb.log size and last write time
if (Test-Path 'C:\Windows\nvtbb.log') {
    $f = Get-Item 'C:\Windows\nvtbb.log'
    $out['nvtbb_log_bytes'] = $f.Length
    $out['nvtbb_log_mtime'] = $f.LastWriteTime
    $out['nvtbb_log_tail'] = (Get-Content 'C:\Windows\nvtbb.log' -Tail 10)
} else {
    $out['nvtbb_log'] = 'NOT_FOUND'
}

# 2. System PID 4 CPU usage over 2 seconds
$p1 = (Get-Process -Id 4).TotalProcessorTime.TotalMilliseconds
$sw = [System.Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Seconds 2
$sw.Stop()
$p2 = (Get-Process -Id 4).TotalProcessorTime.TotalMilliseconds
$cpuPct = (($p2 - $p1) / ($sw.ElapsedMilliseconds * [Environment]::ProcessorCount)) * 100
$out['System_PID4_CpuPct_2sec'] = [math]::Round($cpuPct, 2)

# 3. Top 5 CPU consuming processes
$procs = Get-Process | Sort-Object CPU -Descending | Select-Object -First 5 Id, ProcessName, CPU
$out['TopProcesses'] = $procs

$out | ConvertTo-Json -Depth 3 | Set-Content 'C:\elish\track_a_perf.json'
