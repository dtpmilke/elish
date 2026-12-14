Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DbgCheck {
    [DllImport("ntdll.dll")] public static extern int NtQueryInformationProcess(IntPtr h, int infoClass, ref int debugged, int len, out int retLen);
    [DllImport("ntdll.dll")] public static extern int NtQuerySystemInformation(int infoClass, ref int debugged, int len, out int retLen);
}
"@
$dbg = 0; $ret = 0
# SystemKernelDebuggerInformation = 35
$st = [DbgCheck]::NtQuerySystemInformation(35, [ref]$dbg, 4, [ref]$ret)
Write-Output "SystemKernelDebuggerInformation: status=0x$($st.ToString('X8')), value=0x$($dbg.ToString('X8'))"
if (($dbg -band 1) -ne 0) {
    Write-Output "Kernel Debugger is ENABLED on target!"
} else {
    Write-Output "Kernel Debugger is NOT enabled on target."
}
