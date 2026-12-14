$log = "C:\elish\fo2_race_now.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

$code = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class Fo2Nav {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint uCode, uint uMapType);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static void Tap(byte vk, int holdMs) {
        byte scan = (byte)MapVirtualKey(vk, 0);
        uint ext = (vk == 0x25 || vk == 0x26 || vk == 0x27 || vk == 0x28) ? 1u : 0u;
        keybd_event(vk, scan, ext, UIntPtr.Zero);
        System.Threading.Thread.Sleep(holdMs);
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
[Fo2Nav]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300

# Enter Single Player
[Fo2Nav]::Tap(0x0D, 80)
Start-Sleep -Milliseconds 1200
[Fo2Nav]::Capture("C:\elish\cap1.png")

# Right to Quick Race -> Enter -> Enter (track/class) -> Enter (car)
[Fo2Nav]::Tap(0x27, 80)
Start-Sleep -Milliseconds 600
[Fo2Nav]::Tap(0x0D, 80)
Start-Sleep -Milliseconds 1200
[Fo2Nav]::Capture("C:\elish\cap2.png")

[Fo2Nav]::Tap(0x0D, 80)
Start-Sleep -Milliseconds 1200
[Fo2Nav]::Capture("C:\elish\cap3.png")

[Fo2Nav]::Tap(0x0D, 80)
Start-Sleep -Milliseconds 1200
[Fo2Nav]::Tap(0x0D, 80)
Start-Sleep -Seconds 16

$p2 = Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object -First 1
if ($p2) {
    "Alive Responding=$($p2.Responding)" | Add-Content $log
    [Fo2Nav]::Capture("C:\elish\cap4.png")
} else {
    "CRASHED/EXITED during race load!" | Add-Content $log
    $ev = Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2} -MaxEvents 3 -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'FlatOut2' }
    if ($ev) { $ev[0].Message | Add-Content $log }
}
