$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\fo2_exp2'
Remove-Item $outDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$log = "$outDir\exp2.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

Get-Process FlatOut2, elishpad, TBVGPE -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400

$gameDir = 'C:\Games\FlatOut 2'
Copy-Item "$gameDir\FlatOut2.exe.orig" "$gameDir\FlatOut2.exe" -Force
Remove-Item "$gameDir\dgVoodoo.conf","$gameDir\d3d9.dll","$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
Copy-Item 'C:\elish\pkg\dxwrapper_stub_d3d9.dll' "$gameDir\d3d9.dll" -Force
Copy-Item 'C:\elish\pkg\dxwrapper.dll' "$gameDir\dxwrapper.dll" -Force
Copy-Item 'C:\elish\pkg\dxwrapper_test.ini' "$gameDir\dxwrapper.ini" -Force

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2Exp2 {
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public KEYBDINPUT ki; [FieldOffset(0)] public MOUSEINPUT mi; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }

    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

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
[Fo2Exp2]::SetProcessDPIAware() | Out-Null

# Regenerate clean device.cfg via Setup dialog
$cfgPath = "$gameDir\Savegame\device.cfg"
Remove-Item $cfgPath -Force -ErrorAction SilentlyContinue
$p0 = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 4
$p0.Refresh()
"Setup t=4s Exited=$($p0.HasExited) Title='$($p0.MainWindowTitle)'" | Add-Content $log
if (-not $p0.HasExited) {
    [Fo2Exp2]::SetForegroundWindow($p0.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2Exp2]::TapScan(0x0D, 0x1C, $false)
    Start-Sleep -Seconds 2
    Stop-Process -Id $p0.Id -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Milliseconds 500
if (-not (Test-Path $cfgPath)) { "ERROR: device.cfg not created" | Add-Content $log; exit }
$b = [IO.File]::ReadAllBytes($cfgPath)
[Array]::Copy([BitConverter]::GetBytes([int]1280), 0, $b, 120, 4)
[Array]::Copy([BitConverter]::GetBytes([int]800), 0, $b, 124, 4)
[Array]::Copy([BitConverter]::GetBytes([int]2), 0, $b, 148, 4)
[Array]::Copy([BitConverter]::GetBytes([int]0), 0, $b, 152, 4)
[Array]::Copy([BitConverter]::GetBytes([int]0), 0, $b, 156, 4)
[IO.File]::WriteAllBytes($cfgPath, $b)
"Patched device.cfg to 1280x800 aspect=2" | Add-Content $log

$p = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 6
$p.Refresh()
if ($p.HasExited) { "Early exit 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
"Game PID=$($p.Id) Title='$($p.MainWindowTitle)'" | Add-Content $log

# Wait past intros (20s total)
Start-Sleep -Seconds 15
$p.Refresh()
if ($p.HasExited) { "Exited at 21s 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
[Fo2Exp2]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 400
[Fo2Exp2]::Capture("$outDir\01_start.png")

# Press Start -> Profile -> Main Menu -> Single Player -> Right (Quick Race) -> Forest -> Timberlands 1 -> Car -> Race!
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Exp2]::Capture("$outDir\02_profile.png")
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400
[Fo2Exp2]::Capture("$outDir\03_mainmenu.png")
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp2]::TapScan(0x27, 0x4D, $true); Start-Sleep -Milliseconds 700
[Fo2Exp2]::Capture("$outDir\04_quickrace.png")
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp2]::Capture("$outDir\05_garage.png")
[Fo2Exp2]::TapScan(0x0D, 0x1C, $false)

for ($s = 5; $s -le 30; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        break
    }
    "t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
    if ($s -in 5, 15, 25, 30) {
        [Fo2Exp2]::Capture("$outDir\06_race_${s}s.png")
    }
}
Copy-Item "$gameDir\dxwrapper*.log" $outDir -Force -ErrorAction SilentlyContinue
if (-not $p.HasExited -and (Test-Path 'C:\elish\fo2_threads.exe')) {
    & C:\elish\fo2_threads.exe | Out-File "$outDir\threads.txt" -Encoding utf8
}
"Done $(Get-Date)" | Add-Content $log
