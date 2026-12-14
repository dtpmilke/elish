$ErrorActionPreference = 'Continue'
$baseOut = 'C:\elish\fo2_variants'
Remove-Item $baseOut -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $baseOut | Out-Null
$summary = "$baseOut\summary.log"
"Start $(Get-Date)" | Out-File $summary -Encoding utf8

$gameDir = 'C:\Games\FlatOut 2'
$dumpDir = 'C:\elish\dumps'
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

public class Fo2Var {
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
[Fo2Var]::SetProcessDPIAware() | Out-Null

function Run-Variant($name, $iniBody) {
    $vDir = "$baseOut\$name"
    New-Item -ItemType Directory -Force -Path $vDir | Out-Null
    Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 400
    Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
    Remove-Item "$gameDir\dxwrapper*.log" -Force -ErrorAction SilentlyContinue
    if (Test-Path "$gameDir\Savegame\device.cfg.bak2560") {
        Copy-Item "$gameDir\Savegame\device.cfg.bak2560" "$gameDir\Savegame\device.cfg" -Force
    }
    Set-Content -Path "$gameDir\dxwrapper.ini" -Value $iniBody -Encoding ASCII
    "=== VARIANT $name $(Get-Date) ===" | Add-Content $summary

    $p = Start-Process -FilePath "$gameDir\FlatOut2.exe" -WorkingDirectory $gameDir -PassThru
    Start-Sleep -Seconds 19
    $p.Refresh()
    if ($p.HasExited) { "Early exit 0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary; return $false }
    [Fo2Var]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300

    # Skip intro -> Press Start -> Profile -> MainMenu -> SinglePlayer -> Right (QuickRace) -> Forest -> Timberlands1 -> Car -> Start
    [Fo2Var]::TapScan(0x20, 0x39, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::TapScan(0x27, 0x4D, $true);  Start-Sleep -Milliseconds 700
    [Fo2Var]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1100
    [Fo2Var]::Capture("$vDir\garage.png")
    [Fo2Var]::TapScan(0x0D, 0x1C, $false)

    $aliveAndResponding = $false
    for ($s = 5; $s -le 25; $s += 5) {
        Start-Sleep -Seconds 5
        $p.Refresh()
        if ($p.HasExited) {
            "  EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $summary
            break
        }
        "  t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $summary
        if ($s -in 10, 20, 25) {
            [Fo2Var]::Capture("$vDir\race_${s}s.png")
        }
        if ($s -eq 25 -and $p.Responding) { $aliveAndResponding = $true }
    }
    Copy-Item "$gameDir\dxwrapper*.log" $vDir -Force -ErrorAction SilentlyContinue
    Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $vDir -Force }
    if (-not $p.HasExited -and (Test-Path 'C:\elish\fo2_threads.exe')) {
        & C:\elish\fo2_threads.exe | Out-File "$vDir\threads.txt" -Encoding utf8
    }
    return $aliveAndResponding
}

$ini1 = @"
[General]
DisableLogging = 0
[Compatibility]
D3d9to9Ex = 0
EnableD3d9Wrapper = 1
SingleProcAffinity = 0
[d3d9]
EnableVSync = 1
EnableWindowMode = 1
WindowModeBorder = 0
FullscreenWindowMode = 1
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
FlipEx = 1
DisableMaxWindowedMode = 1
ForceMixedVertexProcessing = 1
ForceSystemMemVertexCache = 1
"@

$ok1 = Run-Variant 'v1_9_win_allcores' $ini1
if (-not $ok1) {
    $ok2 = Run-Variant 'v2_9ex_sysmem' $ini2
    "v2 result=$ok2" | Add-Content $summary
} else {
    "v1 PASSED!" | Add-Content $summary
}
"Done $(Get-Date)" | Add-Content $summary
