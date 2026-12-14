$ErrorActionPreference = 'Continue'
$baseOut = 'C:\elish\fo2_final'
$dumpDir = 'C:\elish\dumps'
$gameDir = 'C:\Games\FlatOut 2'
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400
Remove-Item $baseOut -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $baseOut | Out-Null
$summary = "$baseOut\summary.log"
"Start $(Get-Date)" | Out-File $summary -Encoding utf8

Copy-Item "$gameDir\FlatOut2.exe.orig" "$gameDir\FlatOut2.exe" -Force
$optPath = "$gameDir\Savegame\options.cfg"
$optOrig = "$gameDir\Savegame\options.cfg.orig"
if (-not (Test-Path $optOrig)) { Copy-Item $optPath $optOrig -Force }
Copy-Item $optOrig $optPath -Force

Remove-Item "$gameDir\dgVoodoo.conf","$gameDir\d3d9.dll","$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
Copy-Item 'C:\elish\pkg\dxwrapper_stub_d3d9.dll' "$gameDir\d3d9.dll" -Force
Copy-Item 'C:\elish\pkg\dxwrapper.dll' "$gameDir\dxwrapper.dll" -Force

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2Final {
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
    public static string CaptureAndHash(string path) {
        SetProcessDPIAware();
        Rectangle b = Screen.PrimaryScreen.Bounds;
        using (Bitmap bmp = new Bitmap(b.Width, b.Height)) {
            using (Graphics g = Graphics.FromImage(bmp)) { g.CopyFromScreen(b.Location, Point.Empty, b.Size); }
            bmp.Save(path, ImageFormat.Png);
            System.Text.StringBuilder sb = new System.Text.StringBuilder();
            for (int i = 1; i <= 6; i++) {
                Color c = bmp.GetPixel(b.Width * i / 7, b.Height * 2 / 3);
                sb.AppendFormat("{0:X2}{1:X2}{2:X2}_", c.R, c.G, c.B);
            }
            return sb.ToString();
        }
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing, System.Windows.Forms
[Fo2Final]::SetProcessDPIAware() | Out-Null

function Run-One($name, $iniBody, $lowOpt) {
    $vDir = "$baseOut\$name"
    New-Item -ItemType Directory -Force -Path $vDir | Out-Null
    Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 400
    Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
    Remove-Item "$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
    Copy-Item "$gameDir\Savegame\device.cfg.bak2560" "$gameDir\Savegame\device.cfg" -Force
    Copy-Item $optOrig $optPath -Force
    if ($lowOpt) {
        $cfg = Get-Content $optPath -Raw
        $cfg = $cfg -replace 'Settings\.Visual\.AlphaBlend = TRUE', 'Settings.Visual.AlphaBlend = FALSE'
        $cfg = $cfg -replace 'Settings\.Visual\.SunFlare = TRUE', 'Settings.Visual.SunFlare = FALSE'
        $cfg = $cfg -replace 'Settings\.Visual\.TrackDetail = 2', 'Settings.Visual.TrackDetail = 0'
        $cfg = $cfg -replace 'Settings\.Visual\.Visibility = 100', 'Settings.Visual.Visibility = 50'
        Set-Content -Path $optPath -Value $cfg -Encoding ASCII
    }
    Set-Content -Path "$gameDir\dxwrapper.ini" -Value $iniBody -Encoding ASCII

    "=== $name $(Get-Date) ===" | Add-Content $summary
    $p = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru

    # Intro copyright lasts ~24-26s, then video skips with Space and loads Press Start (~5s)
    Start-Sleep -Seconds 28
    $p.Refresh()
    if ($p.HasExited) { "  EXITED at 28s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary; return $false }
    [Fo2Final]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2Final]::TapScan(0x20, 0x39, $false) # Space skips movie -> triggers load to Press Start
    Start-Sleep -Seconds 5
    [Fo2Final]::CaptureAndHash("$vDir\01_pressstart.png") | Out-Null

    [Fo2Final]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300 # Press Start -> Profile
    [Fo2Final]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300 # Profile -> Main Menu
    [Fo2Final]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300 # Single Player
    [Fo2Final]::CaptureAndHash("$vDir\02_sp.png") | Out-Null

    # Single Race: Right -> Enter (Forest) -> Enter (Timberlands 1) -> Enter (Chili) -> Enter (Load)
    [Fo2Final]::TapScan(0x27, 0x4D, $true);  Start-Sleep -Milliseconds 800
    [Fo2Final]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2Final]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2Final]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2Final]::CaptureAndHash("$vDir\03_car.png") | Out-Null
    [Fo2Final]::TapScan(0x0D, 0x1C, $false)

    for ($s = 5; $s -le 30; $s += 5) {
        Start-Sleep -Seconds 5
        $p.Refresh()
        if ($p.HasExited) {
            "  EXITED at +${s}s" | Add-Content $summary
            break
        }
        $h = ''
        if ($s -in 10, 15, 20, 25, 30) {
            $h = [Fo2Final]::CaptureAndHash("$vDir\04_race_${s}s.png")
        }
        "  t=+${s}s Resp=$($p.Responding) CPU=$($p.CPU) hash=$h" | Add-Content $summary
        if ($s -eq 20) {
            [Fo2Final]::Key(0x26, 0x48, $true, $true)
            Start-Sleep -Milliseconds 2000
            [Fo2Final]::Key(0x26, 0x48, $true, $false)
        }
    }
    Copy-Item "$gameDir\dxwrapper*.log" $vDir -Force -ErrorAction SilentlyContinue
    Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $vDir -Force }
    if (-not $p.HasExited -and (Test-Path 'C:\elish\fo2_threads.exe')) {
        & C:\elish\fo2_threads.exe | Out-File "$vDir\threads.txt" -Encoding utf8
    }
    Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    return $true
}

$ini1 = @"
[General]
DisableLogging = 0
[Compatibility]
D3d9to9Ex = 0
D3d9on12 = 1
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

$ini2 = @"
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

Run-One 'E_9on12_clean' $ini1 $false | Out-Null
Run-One 'F_9ex_lowgfx'  $ini2 $true  | Out-Null
Copy-Item $optOrig $optPath -Force
"Done $(Get-Date)" | Add-Content $summary
