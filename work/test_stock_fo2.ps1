$log = "C:\elish\fo2_test.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500

$code = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class Fo2Test {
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

$p = Start-Process -FilePath "C:\Games\FlatOut 2\FlatOut2.exe" -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
Start-Sleep -Seconds 6
$p.Refresh()
"After 6s: HasExited=$($p.HasExited) Title=$($p.MainWindowTitle)" | Add-Content $log
if ($p.HasExited) {
    "Exited early with code $($p.ExitCode)" | Add-Content $log
    exit
}
try { $p.ProcessorAffinity = [IntPtr]240; $p.PriorityClass = 'High' } catch {}
[Fo2Test]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 500

# Skip intro / Press Start / Profile / Single Player
[Fo2Test]::Tap(0x20, 80) # Space
Start-Sleep -Milliseconds 1500
[Fo2Test]::Tap(0x0D, 80) # Enter
Start-Sleep -Milliseconds 1500
[Fo2Test]::Tap(0x0D, 80) # Enter
Start-Sleep -Milliseconds 1500
[Fo2Test]::Tap(0x0D, 80) # Enter
Start-Sleep -Milliseconds 1500
[Fo2Test]::Tap(0x0D, 80) # Enter (just in case)
Start-Sleep -Milliseconds 1500

[Fo2Test]::Capture("C:\elish\fo2_garage.png")
"Captured fo2_garage.png" | Add-Content $log

# Try Single Player -> Quick Race -> Race
[Fo2Test]::Tap(0x27, 80) # Right
Start-Sleep -Milliseconds 700
[Fo2Test]::Tap(0x0D, 80) # Enter
Start-Sleep -Milliseconds 1200
[Fo2Test]::Tap(0x0D, 80) # Enter
Start-Sleep -Milliseconds 1200
[Fo2Test]::Tap(0x0D, 80) # Enter
Start-Sleep -Seconds 15

$p.Refresh()
"After race load 15s: HasExited=$($p.HasExited) Responding=$($p.Responding)" | Add-Content $log
[Fo2Test]::Capture("C:\elish\fo2_race.png")
"Captured fo2_race.png" | Add-Content $log
