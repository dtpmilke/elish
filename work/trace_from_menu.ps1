$log = "C:\elish\fo2_menu_trace.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

$code = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class Fo2M {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint uCode, uint uMapType);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static void Tap(byte vk) {
        byte scan = (byte)MapVirtualKey(vk, 0);
        uint ext = (vk == 0x25 || vk == 0x26 || vk == 0x27 || vk == 0x28) ? 1u : 0u;
        keybd_event(vk, scan, ext, UIntPtr.Zero);
        System.Threading.Thread.Sleep(80);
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
if (-not $p) { "FlatOut2 not running" | Add-Content $log; exit }
[Fo2M]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300

# In MAIN MENU -> SINGLE PLAYER
[Fo2M]::Tap(0x0D); Start-Sleep -Milliseconds 1000
# In SINGLE PLAYER -> Right to QUICK RACE -> Enter
[Fo2M]::Tap(0x27); Start-Sleep -Milliseconds 600
[Fo2M]::Tap(0x0D); Start-Sleep -Milliseconds 1000
# SELECT RACE TYPE -> Enter (FOREST)
[Fo2M]::Tap(0x0D); Start-Sleep -Milliseconds 1000
# SELECT RACE -> Enter (Timberlands 1)
[Fo2M]::Tap(0x0D); Start-Sleep -Milliseconds 1000
# GARAGE / CAR? Capture!
[Fo2M]::Capture("C:\elish\m_garage.png")
# Enter (select car / start race)
[Fo2M]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2M]::Tap(0x0D)

for ($s = 5; $s -le 40; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s! ExitCode=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        exit
    }
    "t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
    if ($s -eq 15 -or $s -eq 25 -or $s -eq 40) {
        [Fo2M]::Capture("C:\elish\m_${s}.png")
    }
}
