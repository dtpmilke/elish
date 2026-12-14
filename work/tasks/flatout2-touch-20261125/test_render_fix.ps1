$ErrorActionPreference = 'Continue'
$baseOut = 'C:\elish\fo2_rfix'
$dumpDir = 'C:\elish\dumps'
$gameDir = 'C:\Games\FlatOut 2'
Remove-Item $baseOut -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $baseOut | Out-Null
$summary = "$baseOut\summary.log"
"Start $(Get-Date)" | Out-File $summary -Encoding utf8

Copy-Item "$gameDir\FlatOut2.exe.orig" "$gameDir\FlatOut2.exe" -Force
Remove-Item "$gameDir\dgVoodoo.conf","$gameDir\d3d9.dll","$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
Copy-Item 'C:\elish\pkg\dxwrapper_stub_d3d9.dll' "$gameDir\d3d9.dll" -Force
Copy-Item 'C:\elish\pkg\dxwrapper.dll' "$gameDir\dxwrapper.dll" -Force

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2RFix {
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
            // Sample 16 pixels across middle band to detect scene/motion change reliably
            System.Text.StringBuilder sb = new System.Text.StringBuilder();
            for (int i = 1; i <= 8; i++) {
                Color c = bmp.GetPixel(b.Width * i / 9, b.Height / 2);
                sb.AppendFormat("{0:X2}{1:X2}{2:X2}_", c.R, c.G, c.B);
            }
            return sb.ToString();
        }
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing, System.Windows.Forms
[Fo2RFix]::SetProcessDPIAware() | Out-Null

function Test-Variant($name, $iniBody) {
    $vDir = "$baseOut\$name"
    New-Item -ItemType Directory -Force -Path $vDir | Out-Null
    Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
    Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
    Remove-Item "$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
    Copy-Item "$gameDir\Savegame\device.cfg.bak2560" "$gameDir\Savegame\device.cfg" -Force
    Set-Content -Path "$gameDir\dxwrapper.ini" -Value $iniBody -Encoding ASCII

    "=== $name $(Get-Date) ===" | Add-Content $summary
    $p = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru

    # Copyright+intro settles by ~29-30s; Wait 30s then Enter x4 -> Single Player
    Start-Sleep -Seconds 30
    $p.Refresh()
    if ($p.HasExited) { "  EXITED at 30s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary; return $false }
    [Fo2RFix]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2RFix]::CaptureAndHash("$vDir\01_t30s.png") | Out-Null

    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400  # skip video / Press Start
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400  # Press Start / Profile
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400  # Profile / Main Menu
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1400  # Single Player
    $hMenu = [Fo2RFix]::CaptureAndHash("$vDir\02_sp.png")

    # Quick Race: Right -> Single Race, Enter -> Forest, Enter -> Timberlands 1, Enter -> Chili, Enter -> Race
    [Fo2RFix]::TapScan(0x27, 0x4D, $true);  Start-Sleep -Milliseconds 800
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
    [Fo2RFix]::CaptureAndHash("$vDir\03_car.png") | Out-Null
    [Fo2RFix]::TapScan(0x0D, 0x1C, $false)

    $hashes = @()
    $ok = $false
    for ($s = 5; $s -le 35; $s += 5) {
        Start-Sleep -Seconds 5
        $p.Refresh()
        if ($p.HasExited) {
            "  EXITED at +${s}s" | Add-Content $summary
            break
        }
        "  t=+${s}s Resp=$($p.Responding) CPU=$($p.CPU)" | Add-Content $summary
        if ($s -in 10, 15, 20, 25, 30, 35) {
            $h = [Fo2RFix]::CaptureAndHash("$vDir\04_race_${s}s.png")
            $hashes += $h
            "    hash_${s}s=$h" | Add-Content $summary
        }
        if ($s -eq 25) {
            [Fo2RFix]::Key(0x26, 0x48, $true, $true)
            Start-Sleep -Milliseconds 2200
            [Fo2RFix]::Key(0x26, 0x48, $true, $false)
        }
    }
    Copy-Item "$gameDir\dxwrapper*.log" $vDir -Force -ErrorAction SilentlyContinue
    Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $vDir -Force }
    if ($hashes.Count -ge 3 -and -not $p.HasExited -and $p.Responding -and ($hashes[-1] -ne $hashes[-2] -or $hashes[-2] -ne $hashes[-3])) {
        $ok = $true
    }
    "  $name aliveChanged=$ok" | Add-Content $summary
    return $ok
}

$iniC = @"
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
ForceMixedVertexProcessing = 0
ForceSystemMemVertexCache = 1
"@

$iniD = @"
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
ForceMixedVertexProcessing = 0
ForceSystemMemVertexCache = 1
UseShadowBackbuffer = 1
"@

$iniE = @"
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
ForceMixedVertexProcessing = 0
ForceSystemMemVertexCache = 1
"@

$rC = Test-Variant 'C_sysmem_nomix' $iniC
if (-not $rC) {
    $rD = Test-Variant 'D_sysmem_flipex_shadow' $iniD
    if (-not $rD) {
        Test-Variant 'E_9on12_sysmem' $iniE | Out-Null
    }
}
"Done $(Get-Date)" | Add-Content $summary
