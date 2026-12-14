Add-Type -TypeDefinition '
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
public class CoreBench {
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentThread();
    [DllImport("kernel32.dll")] static extern UIntPtr SetThreadAffinityMask(IntPtr hThread, UIntPtr dwThreadAffinityMask);
    public static double RunCore(int core) {
        SetThreadAffinityMask(GetCurrentThread(), (UIntPtr)(1UL << core));
        // warmup
        ulong x = 1;
        for (int i = 0; i < 20000000; i++) { x = x * 6364136223846793005UL + 1442695040888963407UL; }
        var sw = Stopwatch.StartNew();
        for (int i = 0; i < 200000000; i++) { x = x * 6364136223846793005UL + 1442695040888963407UL; }
        sw.Stop();
        if (x == 0) Console.Write("");
        return sw.Elapsed.TotalMilliseconds;
    }
}'
$t0 = [CoreBench]::RunCore(0)
$t4 = [CoreBench]::RunCore(4)
$t7 = [CoreBench]::RunCore(7)
"Core 0 (Silver, expect 1805 MHz): $([math]::Round($t0,1)) ms"
"Core 4 (Gold,   expect 2419 MHz): $([math]::Round($t4,1)) ms"
"Core 7 (Prime,  expect 2842 MHz): $([math]::Round($t7,1)) ms"
"Ratio Gold/Prime = $([math]::Round($t4 / $t7, 3)) (expected 2842/2419 = 1.175)"
"Ratio Silver/Prime = $([math]::Round($t0 / $t7, 2))x"
