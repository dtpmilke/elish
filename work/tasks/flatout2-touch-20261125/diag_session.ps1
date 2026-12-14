$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\fo2_diag'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$log = "$outDir\diag.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

Get-Process FlatOut2, elishpad, TBVGPE -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400

# Ensure clean stock FlatOut2.exe and no stray wrappers
$gameDir = 'C:\Games\FlatOut 2'
if (Test-Path "$gameDir\FlatOut2.exe.orig") {
    Copy-Item "$gameDir\FlatOut2.exe.orig" "$gameDir\FlatOut2.exe" -Force
}
Remove-Item "$gameDir\d3d9.dll","$gameDir\dgVoodoo.conf","$gameDir\dxwrapper.dll","$gameDir\dxwrapper.ini" -Force -ErrorAction SilentlyContinue
$sha = (Get-FileHash "$gameDir\FlatOut2.exe" -Algorithm SHA1).Hash
"Stock EXE SHA1=$sha" | Add-Content $log

# Log device.cfg resolution
$cfgPath = "$gameDir\Savegame\device.cfg"
if (Test-Path $cfgPath) {
    $b = [IO.File]::ReadAllBytes($cfgPath)
    $w = [BitConverter]::ToInt32($b, 120)
    $h = [BitConverter]::ToInt32($b, 124)
    $asp = [BitConverter]::ToInt32($b, 148)
    $tb = [BitConverter]::ToInt32($b, 152)
    $pp = [BitConverter]::ToInt32($b, 156)
    "device.cfg: ${w}x${h} aspect=$asp tb=$tb pp=$pp" | Add-Content $log
}

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2Util {
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public KEYBDINPUT ki; [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public HARDWAREINPUT hi; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct HARDWAREINPUT { public uint uMsg; public ushort wParamL, wParamH; }

    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);

    public static void ClickCenter(int w, int h) {
        SetProcessDPIAware();
        SetCursorPos(w / 2, h / 2);
        INPUT[] inp = new INPUT[2];
        inp[0].type = 0; inp[0].u.mi.dwFlags = 0x0002;
        inp[1].type = 0; inp[1].u.mi.dwFlags = 0x0004;
        SendInput(2, inp, Marshal.SizeOf(typeof(INPUT)));
    }

    public static void TapScan(ushort vk, ushort scan, bool ext) {
        INPUT[] down = new INPUT[1];
        down[0].type = 1;
        down[0].u.ki.wVk = vk;
        down[0].u.ki.wScan = scan;
        down[0].u.ki.dwFlags = 0x0008 | (ext ? 0x0001u : 0u);
        SendInput(1, down, Marshal.SizeOf(typeof(INPUT)));
        System.Threading.Thread.Sleep(120);
        INPUT[] up = new INPUT[1];
        up[0].type = 1;
        up[0].u.ki.wVk = vk;
        up[0].u.ki.wScan = scan;
        up[0].u.ki.dwFlags = 0x0008 | 0x0002 | (ext ? 0x0001u : 0u);
        SendInput(1, up, Marshal.SizeOf(typeof(INPUT)));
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
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing, System.Windows.Forms
[Fo2Util]::SetProcessDPIAware() | Out-Null
$scr = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
"Interactive Screen: $($scr.Width)x$($scr.Height)" | Add-Content $log

$p = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 6
$p.Refresh()
if ($p.HasExited) { "Early exit 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
try { $p.ProcessorAffinity = [IntPtr]240; $p.PriorityClass = 'High' } catch {}
"Launched PID=$($p.Id) Title='$($p.MainWindowTitle)'" | Add-Content $log

# Wait past intro videos (~18s total)
Start-Sleep -Seconds 14
$p.Refresh()
if ($p.HasExited) { "Exited at 20s 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
[Fo2Util]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
[Fo2Util]::ClickCenter($scr.Width, $scr.Height)
Start-Sleep -Milliseconds 500
[Fo2Util]::Capture("$outDir\01_start.png")

# Press Enter (Start -> Profile -> Main Menu)
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\02_after_enter1.png")
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\03_after_enter2.png")
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\04_after_enter3.png")

# Try Single Player -> Right (Quick Race) -> Enter x4
[Fo2Util]::TapScan(0x27, 0x4D, $true); Start-Sleep -Milliseconds 800
[Fo2Util]::Capture("$outDir\05_after_right.png")
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\06_track1.png")
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\07_track2.png")
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\08_garage.png")
[Fo2Util]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Util]::Capture("$outDir\09_after_car.png")

for ($s = 5; $s -le 35; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s ExitCode=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        break
    }
    "t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
    if ($s -in 10, 20, 35) {
        [Fo2Util]::Capture("$outDir\10_wait_${s}s.png")
    }
}
if (-not $p.HasExited -and (Test-Path 'C:\elish\fo2_threads.exe')) {
    & C:\elish\fo2_threads.exe | Out-File "$outDir\threads.txt" -Encoding utf8
}
"Done $(Get-Date)" | Add-Content $log
