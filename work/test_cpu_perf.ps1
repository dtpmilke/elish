$ErrorActionPreference = 'Continue'

$code = @"
using System;
using System.Diagnostics;
using System.Threading;

public class CpuPerf {
    public static long BenchCore(int coreIndex, int durationMs) {
        ProcessThread thread = null;
        int currentThreadId = AppDomain.GetCurrentThreadId();
        Process currentProcess = Process.GetCurrentProcess();
        foreach (ProcessThread t in currentProcess.Threads) {
            if (t.Id == currentThreadId) {
                thread = t;
                break;
            }
        }

        if (thread != null) {
            thread.ProcessorAffinity = (IntPtr)(1 << coreIndex);
        }

        Stopwatch sw = Stopwatch.StartNew();
        long count = 0;
        while (sw.ElapsedMilliseconds < durationMs) {
            // Intensive arithmetic
            count++;
        }
        return count;
    }
}
"@

Add-Type -TypeDefinition $code -Language CSharp

Write-Host "Benchmarking single-thread performance on each cluster..."

foreach ($core in @(0, 4, 7)) {
    # Warmup
    [CpuPerf]::BenchCore($core, 200) | Out-Null
    
    # Run 1 second test
    $ops = [CpuPerf]::BenchCore($core, 1000)
    
    $freq = (Get-Counter -Counter "\Processor Information(0,$core)\Processor Frequency" -ErrorAction SilentlyContinue).CounterSamples[0].CookedValue
    $pct = (Get-Counter -Counter "\Processor Information(0,$core)\% Processor Performance" -ErrorAction SilentlyContinue).CounterSamples[0].CookedValue
    
    Write-Host "Core $core (Affinity 1<<$core): Ops/sec = $ops, Frequency = $freq MHz, PerfPct = $pct%"
}
