$log = "C:\elish\fo2_pdgv.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 300

$exe = "C:\Games\FlatOut 2\FlatOut2.exe"
if (-not (Test-Path "$exe.orig")) {
    Copy-Item $exe "$exe.orig" -Force
}
Copy-Item "C:\elish\FlatOut2_patched.exe" $exe -Force
Copy-Item "C:\Games\dgVoodoo2\MS\x86\D3D9.dll" "C:\Games\FlatOut 2\d3d9.dll" -Force
Copy-Item "C:\elish\dgVoodoo_fo2.conf" "C:\Games\FlatOut 2\dgVoodoo.conf" -Force

$cfg = "C:\Games\FlatOut 2\Savegame\device.cfg"
Remove-Item $cfg -Force -ErrorAction SilentlyContinue

$code = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class Fo2Pdgv {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, int dx, int dy, uint dwData, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint uCode, uint uMapType);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static void FocusWin(IntPtr hwnd) {
        SetProcessDPIAware();
        if (hwnd != IntPtr.Zero) SetForegroundWindow(hwnd);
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

# Step 1: Generate device.cfg for dgVoodoo GeForce 9800 GT
$p0 = Start-Process -FilePath $exe -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
Start-Sleep -Seconds 3
if (-not $p0.HasExited) {
    [Fo2Pdgv]::SetForegroundWindow($p0.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2Pdgv]::Tap(0x0D)
    Start-Sleep -Seconds 2
    Stop-Process -Id $p0.Id -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Milliseconds 500

$b = [IO.File]::ReadAllBytes($cfg)
[Array]::Copy([BitConverter]::GetBytes([int]1280), 0, $b, 120, 4)
[Array]::Copy([BitConverter]::GetBytes([int]800), 0, $b, 124, 4)
[Array]::Copy([BitConverter]::GetBytes([int]2), 0, $b, 148, 4)
[Array]::Copy([BitConverter]::GetBytes([int]1), 0, $b, 152, 4)
[Array]::Copy([BitConverter]::GetBytes([int]0), 0, $b, 156, 4)
[IO.File]::WriteAllBytes($cfg, $b)
"Patched device.cfg to 1280x800 16:10" | Add-Content $log

# Step 2: Launch patched FlatOut2
$p = Start-Process -FilePath $exe -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
try { Start-Sleep -Milliseconds 500; $p.ProcessorAffinity = [IntPtr]240; $p.PriorityClass = 'High' } catch {}

Start-Sleep -Seconds 20
$p.Refresh()
"t=20s HasExited=$($p.HasExited) Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
if ($p.HasExited) { "Exited 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }

[Fo2Pdgv]::FocusWin($p.MainWindowHandle)
Start-Sleep -Milliseconds 500

# Skip intro / Press Start / Select Profile -> Main Menu
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1500
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1500
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1500
$p.Refresh()
"After menu keys: HasExited=$($p.HasExited) CPU=$($p.CPU)" | Add-Content $log
if ($p.HasExited) { "Exited at menu 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
[Fo2Pdgv]::Capture("C:\elish\pdgv_menu.png")

# Single Player -> Quick Race -> Forest -> Timberlands 1 -> Garage
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2Pdgv]::Tap(0x27); Start-Sleep -Milliseconds 600
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1200
$p.Refresh()
if ($p.HasExited) { "Exited at garage 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
[Fo2Pdgv]::Capture("C:\elish\pdgv_garage.png")

# Select Car -> Start Race!
[Fo2Pdgv]::Tap(0x0D); Start-Sleep -Milliseconds 1000
[Fo2Pdgv]::Tap(0x0D)

Start-Sleep -Seconds 18
$p.Refresh()
"After race load: HasExited=$($p.HasExited) Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
if (-not $p.HasExited) {
    [Fo2Pdgv]::Capture("C:\elish\pdgv_race.png")
}
"Done $(Get-Date)" | Add-Content $log
