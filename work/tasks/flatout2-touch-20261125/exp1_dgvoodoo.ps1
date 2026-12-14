$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\fo2_exp1'
Remove-Item $outDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$log = "$outDir\exp1.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

Get-Process FlatOut2, elishpad, TBVGPE -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400

# Enable LocalDumps for FlatOut2.exe
$dumpDir = 'C:\elish\dumps'
New-Item -ItemType Directory -Force -Path $dumpDir | Out-Null
Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
$reg = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps\FlatOut2.exe'
New-Item -Path $reg -Force | Out-Null
Set-ItemProperty -Path $reg -Name 'DumpFolder' -Value $dumpDir -Type ExpandString
Set-ItemProperty -Path $reg -Name 'DumpCount' -Value 5 -Type DWord
Set-ItemProperty -Path $reg -Name 'DumpType' -Value 1 -Type DWord

$gameDir = 'C:\Games\FlatOut 2'
Copy-Item "$gameDir\FlatOut2.exe.orig" "$gameDir\FlatOut2.exe" -Force
Copy-Item 'C:\Games\dgVoodoo2\MS\x86\D3D9.dll' "$gameDir\d3d9.dll" -Force

$dgConf = @"
[General]
OutputAPI                           = d3d11_fl11_0
Adapters                            = all
FullScreenOutput                    = default
FullScreenMode                      = false
ScalingMode                         = stretched_ar
ProgressiveScanlineOrder            = false
EnumerateRefreshRates               = false
Brightness                          = 100
Color                               = 100
Contrast                            = 100
KeepWindowAspectRatio               = true
CaptureMouse                        = false
CenterAppWindow                     = true
DisableScreenSaver                  = true

[GeneralExt]
DeframerSize                        = 1
ImageScaleFactor                    = 1
CursorScaleFactor                   = 0
Resampling                          = bilinear
PresentationModel                   = auto
ColorSpace                          = appdriven
FreeMouse                           = true
WindowedAttributes                  =
FullscreenAttributes                =
FPSLimit                            = 60

[DirectX]
DisableAndPassThru                  = false
Videocard                           = dgVoodoo_virtual_3D_accelerated_card
VRAM                                = 512
Filtering                           = appdriven
DisableMipmapping                   = false
Resolution                          = 1280x800
Antialiasing                        = appdriven
AppControlledDepthBufferBitDepth    = true
dgVoodooWatermark                   = false
FastVideoMemoryAccess               = false

[DirectXExt]
DefaultEnumeratedResolutions        = all
ExtraEnumeratedResolutions          = 1280x800, 1920x1200, 2560x1600
DitheringEffect                     = pure32bit
Dithering                           = appdriven
DepthBuffersBitDepth                = appdriven
Default3DRenderFormat               = argb8888
MaxVSConstRegisters                 = 256
DisplayOutputEnableMask             = 0xffffffff
MSD3DDeviceNames                    = false
RTTexturesForceScaleAndMSAA         = false
SmoothedDepthSampling               = true
"@
Set-Content -Path "$gameDir\dgVoodoo.conf" -Value $dgConf -Encoding ASCII

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2Exp1 {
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
[Fo2Exp1]::SetProcessDPIAware() | Out-Null

# Delete device.cfg and run setup once so dgVoodoo adapter is written cleanly
$cfgPath = "$gameDir\Savegame\device.cfg"
Remove-Item $cfgPath -Force -ErrorAction SilentlyContinue
$p0 = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 4
$p0.Refresh()
"Setup t=4s Exited=$($p0.HasExited) Title='$($p0.MainWindowTitle)'" | Add-Content $log
[Fo2Exp1]::Capture("$outDir\00_setup.png")
if (-not $p0.HasExited) {
    [Fo2Exp1]::SetForegroundWindow($p0.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2Exp1]::TapScan(0x0D, 0x1C, $false)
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

# Launch game!
$p = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 5
$p.Refresh()
if ($p.HasExited) { "Early exit 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
try { $p.ProcessorAffinity = [IntPtr]240; $p.PriorityClass = 'High' } catch {}
"Game PID=$($p.Id) Title='$($p.MainWindowTitle)'" | Add-Content $log

# Skip intros cleanly with Space x3
Start-Sleep -Seconds 8
for ($k = 1; $k -le 3; $k++) {
    $p.Refresh()
    if ($p.HasExited) { "Exited during intro k=$k code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
    [Fo2Exp1]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    [Fo2Exp1]::TapScan(0x20, 0x39, $false)
    Start-Sleep -Seconds 2
}
Start-Sleep -Seconds 3
[Fo2Exp1]::Capture("$outDir\01_press_start.png")

# Enter (Press Start) -> Enter (Profile pfofo) -> Main Menu
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1500
[Fo2Exp1]::Capture("$outDir\02_profile.png")
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1500
[Fo2Exp1]::Capture("$outDir\03_mainmenu.png")

# Single Player -> Right (Quick Race) -> Enter (Forest) -> Enter (Timberlands 1) -> Enter (Car) -> Enter (Start)
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp1]::TapScan(0x27, 0x4D, $true); Start-Sleep -Milliseconds 700
[Fo2Exp1]::Capture("$outDir\04_quickrace.png")
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2Exp1]::Capture("$outDir\05_garage.png")
[Fo2Exp1]::TapScan(0x0D, 0x1C, $false)

for ($s = 5; $s -le 30; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        break
    }
    "t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
    if ($s -in 5, 15, 25, 30) {
        [Fo2Exp1]::Capture("$outDir\06_race_${s}s.png")
    }
}
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | Select-Object Name, Length | Out-String | Add-Content $log
"Done $(Get-Date)" | Add-Content $log
