Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class ForceReset {
    [DllImport("ntdll.dll")] public static extern int RtlAdjustPrivilege(int priv, bool enable, bool client, out bool wasEnabled);
    [DllImport("ntdll.dll")] public static extern int NtShutdownSystem(int action);
}
"@
$was = $false
[ForceReset]::RtlAdjustPrivilege(19, $true, $false, [ref]$was)
[ForceReset]::NtShutdownSystem(1)
