# diag_live_playback.ps1
Write-Host "=== [1/5] CPU FREQUENCIES & UTILIZATION ==="
$cpuFreqs = Get-Counter '\Processor Information(*)\% Processor Utility', '\Processor Information(*)\% Processor Performance' -ErrorAction SilentlyContinue
if ($cpuFreqs) {
    $cpuFreqs.CounterSamples | Where-Object { $_.InstanceName -notmatch '_Total' } | 
        Select-Object Path, InstanceName, CookedValue | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "Processor counters not available, checking Win32_Processor:"
    Get-CimInstance Win32_Processor | Select-Object Name, CurrentClockSpeed, MaxClockSpeed, NumberOfCores, NumberOfLogicalProcessors | Format-List | Out-String | Write-Host
}

Write-Host "`n=== [2/5] TOP THREADS IN EDGE ==="
$edgeProcs = Get-Process -Name "msedge" -ErrorAction SilentlyContinue | Sort-Object CPU -Descending | Select-Object -First 3
foreach ($ep in $edgeProcs) {
    Write-Host "Process $($ep.Name) PID $($ep.Id) CPU $($ep.CPU)s WS $([math]::Round($ep.WS / 1MB)) MB"
    $threads = $ep.Threads | Sort-Object TotalProcessorTime -Descending | Select-Object -First 3
    foreach ($th in $threads) {
        Write-Host "   Thread ID $($th.Id): State $($th.ThreadState), CPU $($th.TotalProcessorTime.TotalSeconds)s, Priority $($th.PriorityLevel)"
    }
}

Write-Host "`n=== [3/5] CHECK EXTENSIONS DIRECTORY ==="
$extDir = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Default\Extensions"
if (Test-Path $extDir) {
    Get-ChildItem $extDir | Select-Object Name, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "No Extensions dir"
}

Write-Host "`n=== [4/5] CHECK DWM & GPU PERFORMANCE COUNTERS ==="
$gpuCounters = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
if ($gpuCounters) {
    $gpuCounters.CounterSamples | Where-Object { $_.CookedValue -gt 0 } | 
        Select-Object InstanceName, CookedValue | Format-Table -AutoSize | Out-String | Write-Host
}

Write-Host "`n=== [5/5] POWER SCHEME & PROCESSOR MANAGEMENT ==="
powercfg /getactivescheme
Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\qcpep8250\Parameters" -ErrorAction SilentlyContinue | Format-List | Out-String | Write-Host
