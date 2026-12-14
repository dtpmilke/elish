# Enable SeDebugPrivilege in current PowerShell session
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class TokenPriv {
    [DllImport("advapi32.dll", ExactSpelling = true, SetLastError = true)]
    internal static extern bool AdjustTokenPrivileges(IntPtr htok, bool disall, ref TOKEN_PRIVILEGES newst, int len, IntPtr prev, IntPtr relen);
    [DllImport("advapi32.dll", ExactSpelling = true, SetLastError = true)]
    internal static extern bool OpenProcessToken(IntPtr h, int acc, ref IntPtr phtok);
    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Auto)]
    internal static extern bool LookupPrivilegeValue(string host, string name, ref long pluid);
    [StructLayout(LayoutKind.Sequential, Pack = 1)]
    internal struct TOKEN_PRIVILEGES {
        public int Count;
        public long Luid;
        public int Attr;
    }
    public static void EnablePrivilege(string priv) {
        IntPtr htok = IntPtr.Zero;
        OpenProcessToken(System.Diagnostics.Process.GetCurrentProcess().Handle, 0x20 | 0x8, ref htok);
        TOKEN_PRIVILEGES tp = new TOKEN_PRIVILEGES();
        tp.Count = 1;
        tp.Luid = 0;
        tp.Attr = 0x2; // SE_PRIVILEGE_ENABLED
        LookupPrivilegeValue(null, priv, ref tp.Luid);
        AdjustTokenPrivileges(htok, false, ref tp, 0, IntPtr.Zero, IntPtr.Zero);
    }
}
"@
[TokenPriv]::EnablePrivilege("SeDebugPrivilege")

Write-Host "--- TOP THREADS IN SYSTEM (PID 4) VIA WIN32_PERFFORMATTEDDATA_PERFPROC_THREAD ---"
Get-CimInstance Win32_PerfFormattedData_PerfProc_Thread |
    Where-Object { $_.Name -like "System/*" } |
    Sort-Object PercentProcessorTime -Descending |
    Select-Object -First 15 Name, IDThread, PercentProcessorTime, PercentUserTime, PercentPrivilegedTime |
    Format-Table -AutoSize

Write-Host "--- THREADS BY TOTAL ELAPSED TIME ---"
Get-CimInstance Win32_PerfRawData_PerfProc_Thread |
    Where-Object { $_.Name -like "System/*" } |
    Sort-Object ElapsedTime -Descending |
    Select-Object -First 15 Name, IDThread, ElapsedTime |
    Format-Table -AutoSize
