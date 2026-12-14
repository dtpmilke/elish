$log = "C:\elish\fo2_real_probe.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

$code = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class Fo2R {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, int dx, int dy, uint dwData, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint uCode, uint uMapType);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static void FocusWin(IntPtr hwnd) {
        SetProcessDPIAware();
        SetForegroundWindow(hwnd);
        SetCursorPos(1280, 800);
        mouse_event(0x0002, 0, 0, 0, UIntPtr.Zero);
        System.Threading.Thread.Sleep(50);
        mouse_event(0x0004, 0, 0, 0, UIntPtr.Zero);
    }
    public static void Tap(byte vk) {
        byte scan = (byte)MapVirtualKey(vk, 0);
        uint ext = (vk == 0x25 || vk == 0x26 || vk == 0x27 || vk == 0x28) ? 1u : 0u;
        keybd_event(vk, scan, ext, UIntPtr.Zero);
        System.Threading.Thread.Sleep(90);
        keybd_event(vk, scan, ext | 2u, UIntPtr.Zero);
    }
    public static void Capture(string path) {
        SetProcessDPIAware();
        Rectangle b = Screen.PrimaryScreen.Bounds;
        using (Bitmap bmp = new Bitmap(b.Width, b.Height)) {
            using (Graphics g = Graphics.FromImage(bmp)) {
                g.CopyFromScreen(b.Location, Point.Empty, b.Size);
            }
            bmp.Save(path, ImageFormat.Png);
        }
    }
}
"@
Add-Type -TypeDefinition $code -ReferencedAssemblies System.Drawing, System.Windows.Forms

$p = Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { "Not running" | Add-Content $log; exit }
[Fo2R]::FocusWin($p.MainWindowHandle)
Start-Sleep -Milliseconds 400
"FG before keys: $([Fo2R]::GetForegroundWindow()) vs FO2=$($p.MainWindowHandle)" | Add-Content $log

# MAIN MENU -> SINGLE PLAYER -> QUICK RACE -> FOREST -> TIMBERLANDS 1 -> CHILI -> START
[Fo2R]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2R]::Tap(0x27); Start-Sleep -Milliseconds 600
[Fo2R]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2R]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2R]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2R]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2R]::Tap(0x0D)

Start-Sleep -Seconds 20
$p.Refresh()
if ($p.HasExited) {
    "EXITED! ExitCode=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
    exit
}
[Fo2R]::Capture("C:\elish\screen_real_hang.png")
"=== Sample 1 $(Get-Date) ===" | Out-File C:\elish\fo2_real_threads.txt -Encoding utf8
& C:\elish\fo2_threads.exe | Add-Content C:\elish\fo2_real_threads.txt
Start-Sleep -Seconds 3
"=== Sample 2 $(Get-Date) ===" | Add-Content C:\elish\fo2_real_threads.txt
& C:\elish\fo2_threads.exe | Add-Content C:\elish\fo2_real_threads.txt
"Done $(Get-Date)" | Add-Content $log
