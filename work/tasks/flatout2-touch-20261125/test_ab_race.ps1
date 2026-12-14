$ErrorActionPreference = 'Continue'
$baseOut = 'C:\elish\fo2_ab'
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

public class Fo2AB {
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public KEYBDINPUT ki; [FieldOffset(0)] public MOUSEINPUT mi; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }

    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

    public static void Key(ushort vk, ushort scan, bool ext, bool down) {
        INPUT[] inp = new INPUT[1];
        inp[0].type = 1; inp[0].u.ki.wVk = vk; inp[0].u.ki.wScan = scan;
        inp[0].u.ki.dwFlags = 0x0008 | (ext ? 0x0001u : 0u) | (down ? 0u : 0x0002u);
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }
    public static void TapScan(ushort vk, ushort scan, bool ext) {
        Key(vk, scan, ext, true); System.Threading.Thread.Sleep(120); Key(vk, scan, ext, false);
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
[Fo2AB]::SetProcessDPIAware() | Out-Null

function Run-MenuToQuickRace($vDir, $p) {
    Start-Sleep -Seconds 20
    $p.Refresh()
    if ($p.HasExited) { "  Exited at 20s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary; return $false }
    [Fo2AB]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300

    # Press Start -> Profile -> Main Menu
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
    [Fo2AB]::Capture("$vDir\01_menu.png")

    # Single Player -> Right (Quick Race) -> Class -> Track -> Car -> Race!
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2AB]::TapScan(0x27, 0x4D, $true);  Start-Sleep -Milliseconds 700
    [Fo2AB]::Capture("$vDir\02_qr.png")
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2AB]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2AB]::Capture("$vDir\03_car.png")
    [Fo2AB]::TapScan(0x0D, 0x1C, $false)

    $lastLen = 0
    $changed = $false
    for ($s = 5; $s -le 25; $s += 5) {
        Start-Sleep -Seconds 5
        $p.Refresh()
        if ($p.HasExited) {
            "  EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary
            return $false
        }
        "  t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $summary
        if ($s -in 10, 15, 20, 25) {
            $shot = "$vDir\04_race_${s}s.png"
            [Fo2AB]::Capture($shot)
            $len = (Get-Item $shot).Length
            if ($s -eq 20) {
                [Fo2AB]::Key(0x26, 0x48, $true, $true)
                Start-Sleep -Milliseconds 1500
                [Fo2AB]::Key(0x26, 0x48, $true, $false)
            }
            if ($lastLen -gt 0 -and [Math]::Abs($len - $lastLen) -gt 2000) {
                $changed = $true
            }
            $lastLen = $len
        }
    }
    "  ScreenChangedDuringWait=$changed" | Add-Content $summary
    return ($p.Responding -and $changed)
}

# === TEST A: dgVoodoo2 arm64_chpe_x86 D3D9.dll (D3D11 backend, no d3d9on12!) ===
$aDir = "$baseOut\A_dgv_chpe"
New-Item -ItemType Directory -Force -Path $aDir | Out-Null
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
"=== TEST A: dgVoodoo2 arm64_chpe_x86 $(Get-Date) ===" | Add-Content $summary

$pA = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
Start-Sleep -Seconds 4
$pA.Refresh()
"  Setup t=4s Title='$($pA.MainWindowTitle)' Exited=$($pA.HasExited)" | Add-Content $summary
if (-not $pA.HasExited -and $pA.MainWindowTitle -match 'v1\.2') {
    [Fo2AB]::SetForegroundWindow($pA.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2AB]::Capture("$aDir\00_setup.png")
    [Fo2AB]::TapScan(0x0D, 0x1C, $false)
}
$okA = Run-MenuToQuickRace $aDir $pA
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $aDir -Force }
if ($okA) {
    "TEST A PASSED!" | Add-Content $summary
    exit
}

# === TEST B: dxwrapper D3d9to9Ex=1, FlipEx=0, WindowMode=1 ===
$bDir = "$baseOut\B_9ex_noflipex"
New-Item -ItemType Directory -Force -Path $bDir | Out-Null
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400
Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
Remove-Item "$gameDir\dgVoodoo.conf","$gameDir\d3d9.dll","$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
Copy-Item 'C:\elish\pkg\dxwrapper_stub_d3d9.dll' "$gameDir\d3d9.dll" -Force
Copy-Item 'C:\elish\pkg\dxwrapper.dll' "$gameDir\dxwrapper.dll" -Force
Copy-Item "$gameDir\Savegame\device.cfg.bak2560" "$gameDir\Savegame\device.cfg" -Force

$iniB = @"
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
FlipEx = 0
DisableMaxWindowedMode = 1
"@
Set-Content -Path "$gameDir\dxwrapper.ini" -Value $iniB -Encoding ASCII
"=== TEST B: dxwrapper D3d9to9Ex=1 FlipEx=0 $(Get-Date) ===" | Add-Content $summary
$pB = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
$okB = Run-MenuToQuickRace $bDir $pB
Copy-Item "$gameDir\dxwrapper*.log" $bDir -Force -ErrorAction SilentlyContinue
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $bDir -Force }
"TEST B result=$okB" | Add-Content $summary
"Done $(Get-Date)" | Add-Content $summary
