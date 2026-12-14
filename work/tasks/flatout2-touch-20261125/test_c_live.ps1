$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\fo2_c_live'
$dumpDir = 'C:\elish\dumps'
Remove-Item $outDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
Remove-Item "$dumpDir\FlatOut2*" -Force -ErrorAction SilentlyContinue
$log = "$outDir\race.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

$cs = @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class Fo2CLive {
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
            for (int i = 1; i <= 8; i++) {
                Color c = bmp.GetPixel(b.Width * i / 9, b.Height * 2 / 3);
                sb.AppendFormat("{0:X2}{1:X2}{2:X2}_", c.R, c.G, c.B);
            }
            return sb.ToString();
        }
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Drawing, System.Windows.Forms
[Fo2CLive]::SetProcessDPIAware() | Out-Null

$p = Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { "Not running" | Add-Content $log; exit }
"Before: PID=$($p.Id) Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
[Fo2CLive]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300
[Fo2CLive]::CaptureAndHash("$outDir\00_before.png") | Out-Null

# SINGLE PLAYER -> CAREER is active -> Right (SINGLE RACE) -> Enter (FOREST) -> Enter (Timberlands 1) -> Enter (Chili) -> Enter (Race!)
[Fo2CLive]::TapScan(0x27, 0x4D, $true);  Start-Sleep -Milliseconds 800
[Fo2CLive]::CaptureAndHash("$outDir\01_sr.png") | Out-Null
[Fo2CLive]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2CLive]::CaptureAndHash("$outDir\02_type.png") | Out-Null
[Fo2CLive]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2CLive]::CaptureAndHash("$outDir\03_track.png") | Out-Null
[Fo2CLive]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2CLive]::CaptureAndHash("$outDir\04_car.png") | Out-Null
[Fo2CLive]::TapScan(0x0D, 0x1C, $false)

for ($s = 5; $s -le 35; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        break
    }
    $h = ''
    if ($s -in 5, 10, 15, 20, 25, 30, 35) {
        $h = [Fo2CLive]::CaptureAndHash("$outDir\05_race_${s}s.png")
    }
    "t=+${s}s Resp=$($p.Responding) CPU=$($p.CPU) hash=$h" | Add-Content $log
    if ($s -eq 25) {
        [Fo2CLive]::Key(0x26, 0x48, $true, $true)
        Start-Sleep -Milliseconds 2500
        [Fo2CLive]::Key(0x26, 0x48, $true, $false)
    }
}
Copy-Item 'C:\Games\FlatOut 2\dxwrapper*.log' $outDir -Force -ErrorAction SilentlyContinue
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $outDir -Force }
if (-not $p.HasExited -and (Test-Path 'C:\elish\fo2_threads.exe')) {
    & C:\elish\fo2_threads.exe | Out-File "$outDir\threads.txt" -Encoding utf8
}
"Done $(Get-Date)" | Add-Content $log
