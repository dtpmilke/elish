$ErrorActionPreference = 'Continue'
$wer = 'C:\ProgramData\Microsoft\Windows\WER\ReportArchive\AppCrash_Speed.exe_7217e1f1ab98839487638aee7f232e6c58e37319_38144c77_48dbe252-ade5-4e17-8b3c-c968a88b3433\Report.wer'
if (Test-Path $wer) {
    Write-Output "=== WER_MODULES_TAIL ==="
    Get-Content $wer -Encoding Unicode | Select-String -Pattern '^(LoadedModule\[|Sig\[)' | Select-Object -Skip 40 -First 60 | ForEach-Object { $_.Line }
}

Write-Output "=== DUMP_PID_9044 ==="
$cs = @'
using System;
using System.IO;
using System.Runtime.InteropServices;
public class MiniDumpHelper {
    [DllImport("dbghelp.dll", SetLastError = true)]
    public static extern bool MiniDumpWriteDump(IntPtr hProcess, uint ProcessId, IntPtr hFile, uint DumpType, IntPtr ExceptionParam, IntPtr UserStreamParam, IntPtr CallbackParam);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern IntPtr OpenProcess(uint dwDesiredAccess, bool bInheritHandle, uint dwProcessId);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool CloseHandle(IntPtr hObject);
    public static int Dump(uint pid, string outPath) {
        IntPtr hProc = OpenProcess(0x1F0FFF, false, pid);
        if (hProc == IntPtr.Zero) return -1;
        try {
            using (FileStream fs = new FileStream(outPath, FileMode.Create, FileAccess.Write)) {
                bool ok = MiniDumpWriteDump(hProc, pid, fs.SafeFileHandle.DangerousGetHandle(), 0x00000000, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero);
                return ok ? 0 : Marshal.GetLastWin32Error();
            }
        } finally { CloseHandle(hProc); }
    }
}
'@
Add-Type -TypeDefinition $cs
$rc = [MiniDumpHelper]::Dump(9044, 'C:\Games\speed-9044-hang.dmp')
Write-Output ("MINIDUMP_RC=" + $rc + " EXISTS=" + (Test-Path 'C:\Games\speed-9044-hang.dmp'))
if (Test-Path 'C:\Games\speed-9044-hang.dmp') {
    Write-Output ("DUMP_BYTES=" + (Get-Item 'C:\Games\speed-9044-hang.dmp').Length)
}
