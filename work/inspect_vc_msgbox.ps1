$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

# Launch GTA VC
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 5

# Inspect all windows of gta-vc (including MessageBox text!)
$enumCode = @'
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public class WinSpy {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr hWnd, EnumProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    public static List<string> DumpForPid(uint targetPid) {
        var res = new List<string>();
        EnumWindows((h, l) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid == targetPid) {
                var sb = new StringBuilder(512); GetWindowText(h, sb, 512);
                var cls = new StringBuilder(256); GetClassName(h, cls, 256);
                res.Add("TOP vis=" + IsWindowVisible(h) + " cls=" + cls + " txt=" + sb);
                EnumChildWindows(h, (ch, cl) => {
                    var csb = new StringBuilder(512); GetWindowText(ch, csb, 512);
                    var ccls = new StringBuilder(256); GetClassName(ch, ccls, 256);
                    if (csb.Length > 0) res.Add("  CHILD cls=" + ccls + " txt=" + csb);
                    return true;
                }, IntPtr.Zero);
            }
            return true;
        }, IntPtr.Zero);
        return res;
    }
}
"@
$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue
if ($p) {
    $lines = [WinSpy]::DumpForPid([uint32]$p.Id)
    $lines | Set-Content -Encoding UTF8 C:\elish\vc_windows.txt
} else {
    "NO_GTA_PROCESS" | Set-Content -Encoding UTF8 C:\elish\vc_windows.txt
}
'@
[IO.File]::WriteAllText("C:\elish\spy_vc.ps1", $enumCode, [Text.Encoding]::UTF8)
$actSpy = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\spy_vc.ps1'
Register-ScheduledTask -TaskName 'spy_vc' -Action $actSpy -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'spy_vc'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'spy_vc' -Confirm:$false -EA SilentlyContinue | Out-Null

Write-Host "=== GTA Windows & Dialog Text ==="
if (Test-Path C:\elish\vc_windows.txt) { Get-Content C:\elish\vc_windows.txt }

Write-Host "=== USB Services & elishusb ==="
Get-Service elishusb, qcpmictcc, qcusbctcpm, urssynopsys, UcmCx0101, UcmTcpciCx0101 -EA SilentlyContinue | Format-Table Name, Status, StartType -AutoSize
