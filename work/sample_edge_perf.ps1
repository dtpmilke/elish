# sample_edge_perf.ps1
Write-Host "=== EDGE PERF COUNTERS (Sampling over 3s) ==="
$pids = (Get-Process -Name "msedge" -ErrorAction SilentlyContinue).Id
Write-Host "Edge PIDs: $($pids -join ', ')"

# Sample GPU engine utilization
$gpuCounters = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
if ($gpuCounters) {
    $active = $gpuCounters.CounterSamples | Where-Object { $_.CookedValue -gt 0 }
    if ($active) {
        $active | Select-Object InstanceName, CookedValue | Format-Table -AutoSize | Out-String | Write-Host
    } else {
        Write-Host "No active GPU engine samples > 0"
    }
}

# Top CPU processes
Get-Process | Sort-Object CPU -Descending | Select-Object -First 8 ProcessName, Id, CPU, WS | Format-Table -AutoSize | Out-String | Write-Host
