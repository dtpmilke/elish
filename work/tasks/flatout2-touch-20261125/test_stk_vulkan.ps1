$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\stk_test'
Remove-Item $outDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$log = "$outDir\test.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

$stkDir = 'C:\Program Files\SuperTuxKart 1.5'
$stkExe = "$stkDir\supertuxkart.exe"
$tracksDir = "$stkDir\data\tracks"
$tracks = Get-ChildItem $tracksDir -Directory -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name
"Tracks: $($tracks -join ', ')" | Add-Content $log

$pick = 'hacienda'
if ($tracks -notcontains $pick) {
    $pick = ($tracks | Where-Object { $_ -notmatch 'cutscene|tutorial|overworld|arena|soccer' } | Select-Object -First 1)
}
"Picked track=$pick" | Add-Content $log

# Check --help output
& $stkExe --help 2>&1 | Select-Object -First 60 | Out-File "$outDir\help.txt" -Encoding utf8

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class StkTest {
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
[StkTest]::SetProcessDPIAware() | Out-Null

function Run-Backend($drv) {
    $dDir = "$outDir\$drv"
    New-Item -ItemType Directory -Force -Path $dDir | Out-Null
    Get-Process supertuxkart -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 400
    $cfgDir = "$env:APPDATA\supertuxkart\config-0.10"
    Remove-Item "$cfgDir\stdout.log" -Force -ErrorAction SilentlyContinue

    "=== Backend $drv $(Get-Date) ===" | Add-Content $log
    $p = Start-Process -FilePath $stkExe -WorkingDirectory $stkDir -ArgumentList @("--render-driver=$drv", '--race-now', "--track=$pick", '--numkarts=6', '--windowed', '--screensize=2560x1600') -PassThru
    for ($s = 4; $s -le 20; $s += 4) {
        Start-Sleep -Seconds 4
        $p.Refresh()
        if ($p.HasExited) {
            "  EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
            break
        }
        "  t=+${s}s Resp=$($p.Responding) Title='$($p.MainWindowTitle)' CPU=$($p.CPU)" | Add-Content $log
        if ($s -in 8, 12, 16, 20) {
            [StkTest]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
            [StkTest]::Capture("$dDir\race_${s}s.png")
        }
        if ($s -eq 12) {
            # Drive forward + steer right briefly
            [StkTest]::Key(0x26, 0x48, $true, $true)
            Start-Sleep -Milliseconds 1800
            [StkTest]::Key(0x27, 0x4D, $true, $true)
            Start-Sleep -Milliseconds 900
            [StkTest]::Key(0x27, 0x4D, $true, $false)
            [StkTest]::Key(0x26, 0x48, $true, $false)
        }
    }
    if (Test-Path "$cfgDir\stdout.log") { Copy-Item "$cfgDir\stdout.log" "$dDir\stdout.log" -Force }
    if (Test-Path "$cfgDir\config.xml") { Copy-Item "$cfgDir\config.xml" "$dDir\config.xml" -Force }
    Get-Process supertuxkart -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}

Run-Backend 'vulkan'
Run-Backend 'directx12'
"Done $(Get-Date)" | Add-Content $log
