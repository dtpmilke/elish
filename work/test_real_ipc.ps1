$ErrorActionPreference = 'Continue'

$code = @"
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;

public class RealBench {
    [DllImport("kernel32.dll")]
    public static extern IntPtr GetCurrentThread();

    [DllImport("kernel32.dll")]
    public static extern UIntPtr SetThreadAffinityMask(IntPtr hThread, UIntPtr dwThreadAffinityMask);

    public static double RunCore(int coreIndex, int ms) {
        IntPtr hThread = GetCurrentThread();
        UIntPtr mask = (UIntPtr)(1UL << coreIndex);
        SetThreadAffinityMask(hThread, mask);

        // Warm up
        Stopwatch sw = Stopwatch.StartNew();
        long warmup = 0;
        while (sw.ElapsedMilliseconds < 50) {
            warmup++;
        }

        // Real measurement
        sw.Restart();
        long count = 0;
        while (sw.ElapsedMilliseconds < ms) {
            // Unrolled loop for pure CPU execution speed
            count += 1;
            count += 2;
            count += 3;
            count += 4;
            count += 5;
            count += 6;
            count += 7;
            count += 8;
        }
        sw.Stop();
        return (double)count * 8.0 / (sw.Elapsed.TotalSeconds * 1000000.0); // Million ops/sec
    }
}
"@

Add-Type -TypeDefinition $code -Language CSharp

Write-Host "Measuring real instruction throughput on each core..."

for ($c = 0; $c -lt 8; $c++) {
    $mops = [RealBench]::RunCore($c, 500)
    $arch = if ($c -lt 4) { "Silver (A55)" } elseif ($c -lt 7) { "Gold (A77)" } else { "Prime (A77+)" }
    Write-Host "Core $c [$arch]: $mops M-ops/sec"
}
