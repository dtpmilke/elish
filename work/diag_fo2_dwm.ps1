$ErrorActionPreference = 'Continue'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

$spy = @'
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public class FoSpy {
    public delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int max);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    public static List<string> Dump(uint target) {
        var res = new List<string>();
        EnumWindows((h, l) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid == target) {
                RECT r; GetWindowRect(h, out r);
                var sb = new StringBuilder(256); GetWindowText(h, sb, 256);
                res.Add(string.Format("h={0} vis={1} iconic={2} rect=({3},{4})-({5},{6}) [{7}x{8}] title='{9}'",
                    h, IsWindowVisible(h), IsIconic(h), r.L, r.T, r.R, r.B, r.R-r.L, r.B-r.T, sb));
            }
            return true;
        }, IntPtr.Zero);
        return res;
    }
}
"@
$p = Get-Process -Name '*flatout*' -EA SilentlyContinue | Select-Object -First 1
if ($p) {
    [FoSpy]::Dump([uint32]$p.Id) | Set-Content -Encoding UTF8 C:\elish\fo_win.txt
} else {
    "NO_FLATOUT" | Set-Content -Encoding UTF8 C:\elish\fo_win.txt
}
'@
[IO.File]::WriteAllText("C:\elish\spy_fo.ps1", $spy, [Text.Encoding]::ASCII)
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\spy_fo.ps1'
Register-ScheduledTask -TaskName 'spy_fo' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'spy_fo'
for ($i=0; $i -lt 10; $i++) { Start-Sleep 1; if ((Get-ScheduledTask -TaskName 'spy_fo').State -eq 'Ready') { break } }
Unregister-ScheduledTask -TaskName 'spy_fo' -Confirm:$false -EA SilentlyContinue | Out-Null

Write-Host "=== FlatOut2 Windows ==="
if (Test-Path C:\elish\fo_win.txt) { Get-Content C:\elish\fo_win.txt }

Write-Host "=== DWM Registry (MPO / OverlayTestMode) ==="
reg query "HKLM\SOFTWARE\Microsoft\Windows\Dwm" 2>&1
