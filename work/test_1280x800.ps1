$log = "C:\elish\fo2_1280.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

"=== Audio Devices ===" | Add-Content $log
Get-PnpDevice -Class MEDIA,AudioEndpoint -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName | Out-String | Add-Content $log

Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 300

# Backup device.cfg once
$cfg = "C:\Games\FlatOut 2\Savegame\device.cfg"
if (-not (Test-Path "$cfg.bak2560")) { Copy-Item $cfg "$cfg.bak2560" }
$b = [IO.File]::ReadAllBytes($cfg)
# Set 1280x800 at 120, 124 and TripleBuffering=1 at 152, PostProcessing=0 at 156
[Array]::Copy([BitConverter]::GetBytes([int]1280), 0, $b, 120, 4)
[Array]::Copy([BitConverter]::GetBytes([int]800), 0, $b, 124, 4)
[Array]::Copy([BitConverter]::GetBytes([int]1), 0, $b, 152, 4)
[Array]::Copy([BitConverter]::GetBytes([int]0), 0, $b, 156, 4)
[IO.File]::WriteAllBytes($cfg, $b)
"Updated device.cfg to 1280x800 TB=1 PP=0" | Add-Content $log

$code = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class Fo2T {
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

$p = Start-Process -FilePath "C:\Games\FlatOut 2\FlatOut2.exe" -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
Start-Sleep -Seconds 15
$p.Refresh()
if ($p.HasExited) { "Early exit 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
try { $p.ProcessorAffinity = [IntPtr]240; $p.PriorityClass = 'High' } catch {}
[Fo2T]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300

# Press Start -> Profile -> Single Player -> Right (Quick Race) -> Forest -> Timberlands 1 -> Car -> Start
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Tap(0x27); Start-Sleep -Milliseconds 700
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2T]::Capture("C:\elish\r1280_garage.png")
[Fo2T]::Tap(0x0D)

for ($s = 5; $s -le 25; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s! ExitCode=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        exit
    }
    "t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
}
[Fo2T]::Capture("C:\elish\r1280_race.png")
"Captured r1280_race.png" | Add-Content $log
