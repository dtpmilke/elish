Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class FastBoot {
    [DllImport("ntdll.dll")] public static extern int RtlAdjustPrivilege(int priv, bool enable, bool client, out bool wasEnabled);
    [DllImport("ntdll.dll")] public static extern int NtShutdownSystem(int action);
}
"@

Write-Output "Flushing volumes..."
Write-VolumeCache C -ErrorAction SilentlyContinue
Write-VolumeCache S -ErrorAction SilentlyContinue

Write-Output "Adjusting SeShutdownPrivilege (19)..."
$was = $false
$s1 = [FastBoot]::RtlAdjustPrivilege(19, $true, $false, [ref]$was)

Write-Output "Calling NtShutdownSystem(1) [Reboot]..."
$s2 = [FastBoot]::NtShutdownSystem(1)
Write-Output "NtShutdownSystem returned: 0x$($s2.ToString('X8'))"
