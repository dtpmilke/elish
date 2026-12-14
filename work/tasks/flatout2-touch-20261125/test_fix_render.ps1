$ErrorActionPreference = 'Continue'
$baseOut = 'C:\elish\fo2_fix'
Remove-Item $baseOut -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $baseOut | Out-Null
$summary = "$baseOut\summary.log"
"Start $(Get-Date)" | Out-File $summary -Encoding utf8

$gameDir = 'C:\Games\FlatOut 2'
$dumpDir = 'C:\elish\dumps'
Copy-Item "$gameDir\FlatOut2.exe.orig" "$gameDir\FlatOut2.exe" -Force

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2Fix {
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public KEYBDINPUT ki; [FieldOffset(0)] public MOUSEINPUT mi; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }

    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

    public static void TapScan(ushort vk, ushort scan, bool ext) {
        INPUT[] down = new INPUT[1];
        down[0].type = 1; down[0].u.ki.wVk = vk; down[0].u.ki.wScan = scan; down[0].u.ki.dwFlags = 0x0008 | (ext ? 0x0001u : 0u);
        SendInput(1, down, Marshal.SizeOf(typeof(INPUT)));
        System.Threading.Thread.Sleep(120);
        INPUT[] up = new INPUT[1];
        up[0].type = 1; up[0].u.ki.wVk = vk; up[0].u.ki.wScan = scan; up[0].u.ki.dwFlags = 0x0008 | 0x0002 | (ext ? 0x0001u : 0u);
        SendInput(1, up, Marshal.SizeOf(typeof(INPUT)));
    }

    public static void Capture(string path) {
        SetProcessDPIAware();
        Rectangle b = Screen.PrimaryScreen.Bounds;
        using (Bitmap bmp = new Bitmap(b.Width, b.Height)) {
            using (Graphics g = Graphics.FromImage(bmp)) { g.CopyFromScreen(b.Location, Point.Empty, b.Size); }
            bmp.Save(path, ImageFormat.Png);
        }
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing, System.Windows.Forms
[Fo2Fix]::SetProcessDPIAware() | Out-Null

function Navigate-And-Race($vDir, $p) {
    # Wait past intros (~19s total)
    Start-Sleep -Seconds 19
    $p.Refresh()
    if ($p.HasExited) { "  Exited at 19s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary; return $false }
    [Fo2Fix]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2Fix]::TapScan(0x20, 0x39, $false); Start-Sleep -Milliseconds 1200  # skip intro if still playing
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Press Start
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Select Profile (pfofo)
    [Fo2Fix]::Capture("$vDir\01_mainmenu.png")
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Single Player
    [Fo2Fix]::TapScan(0x27, 0x4D, $true);  Start-Sleep -Milliseconds 700   # Right -> Quick Race
    [Fo2Fix]::Capture("$vDir\02_qr.png")
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Track Class (Forest)
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Track (Timberlands 1)
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Car (Chili)
    [Fo2Fix]::Capture("$vDir\03_car.png")
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200  # Confirm/Start Race!
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false)

    $ok = $false
    for ($s = 5; $s -le 25; $s += 5) {
        Start-Sleep -Seconds 5
        $p.Refresh()
        if ($p.HasExited) {
            "  EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary
            break
        }
        "  t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $summary
        if ($s -in 5, 15, 25) { [Fo2Fix]::Capture("$vDir\04_race_${s}s.png") }
        if ($s -eq 25 -and $p.Responding) { $ok = $true }
    }
    return $ok
}

# === TEST 1: dxwrapper D3d9to9Ex=1 + ForceSystemMemVertexCache=1 + ForceMixedVertexProcessing=1 ===
$v1Dir = "$baseOut\v1_9ex_sysmem"
New-Item -ItemType Directory -Force -Path $v1Dir | Out-Null
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400
Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
Remove-Item "$gameDir\dgVoodoo.conf","$gameDir\d3d9.dll","$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
Copy-Item 'C:\elish\pkg\dxwrapper_stub_d3d9.dll' "$gameDir\d3d9.dll" -Force
Copy-Item 'C:\elish\pkg\dxwrapper.dll' "$gameDir\dxwrapper.dll" -Force
Copy-Item "$gameDir\Savegame\device.cfg.bak2560" "$gameDir\Savegame\device.cfg" -Force

$iniSys = @"
[General]
DisableLogging = 0
[Compatibility]
D3d9to9Ex = 1
EnableD3d9Wrapper = 1
SingleProcAffinity = 0
[d3d9]
EnableVSync = 1
EnableWindowMode = 1
WindowModeBorder = 0
FullscreenWindowMode = 1
FlipEx = 1
DisableMaxWindowedMode = 1
ForceMixedVertexProcessing = 1
ForceSystemMemVertexCache = 1
"@
Set-Content -Path "$gameDir\dxwrapper.ini" -Value $iniSys -Encoding ASCII
"=== TEST 1: v1_9ex_sysmem $(Get-Date) ===" | Add-Content $summary
$p1 = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
$ok1 = Navigate-And-Race $v1Dir $p1
Copy-Item "$gameDir\dxwrapper*.log" $v1Dir -Force -ErrorAction SilentlyContinue
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $v1Dir -Force }

if ($ok1) {
    "TEST 1 PASSED!" | Add-Content $summary
    exit
}

# === TEST 2: dgVoodoo2 arm64_chpe_x86 D3D9.dll (no device.cfg corruption!) ===
$v2Dir = "$baseOut\v2_dgv_chpe"
New-Item -ItemType Directory -Force -Path $v2Dir | Out-Null
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400
Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
Remove-Item "$gameDir\dxwrapper*","$gameDir\d3d9.dll","$gameDir\dgVoodoo.conf" -Force -ErrorAction SilentlyContinue
Copy-Item 'C:\Games\dgVoodoo2\MS\arm64_chpe_x86\D3D9.dll' "$gameDir\d3d9.dll" -Force

$dgConf = @"
[General]
OutputAPI                           = d3d11_fl11_0
Adapters                            = all
FullScreenOutput                    = default
FullScreenMode                      = false
ScalingMode                         = stretched_ar
KeepWindowAspectRatio               = true
CaptureMouse                        = false
CenterAppWindow                     = true
DisableScreenSaver                  = true

[GeneralExt]
WindowedAttributes                  = borderless, fullscreensize
FullscreenAttributes                =
FPSLimit                            = 60

[DirectX]
DisableAndPassThru                  = false
Videocard                           = dgVoodoo_virtual_3D_accelerated_card
VRAM                                = 512
Filtering                           = appdriven
Resolution                          = unforced
Antialiasing                        = appdriven
AppControlledDepthBufferBitDepth    = true
dgVoodooWatermark                   = false
FastVideoMemoryAccess               = false

[DirectXExt]
DefaultEnumeratedResolutions        = all
ExtraEnumeratedResolutions          = 1280x800, 1920x1200, 2560x1600
RTTexturesForceScaleAndMSAA         = false
SmoothedDepthSampling               = true
"@
Set-Content -Path "$gameDir\dgVoodoo.conf" -Value $dgConf -Encoding ASCII
Remove-Item "$gameDir\Savegame\device.cfg" -Force -ErrorAction SilentlyContinue
"=== TEST 2: v2_dgv_chpe $(Get-Date) ===" | Add-Content $summary

$p2 = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 4
$p2.Refresh()
"  Setup check Title='$($p2.MainWindowTitle)' Exited=$($p2.HasExited)" | Add-Content $summary
if (-not $p2.HasExited -and $p2.MainWindowTitle -match 'v1\.2') {
    [Fo2Fix]::SetForegroundWindow($p2.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2Fix]::Capture("$v2Dir\00_setup.png")
    [Fo2Fix]::TapScan(0x0D, 0x1C, $false) # Click OK -> Setup launches the game itself!
}
$ok2 = Navigate-And-Race $v2Dir $p2
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $v2Dir -Force }
"TEST 2 result=$ok2" | Add-Content $summary
"Done $(Get-Date)" | Add-Content $summary
