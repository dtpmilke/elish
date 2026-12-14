$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\fo2_b_race'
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

public class Fo2BRace {
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public KEYBDINPUT ki; [FieldOffset(0)] public MOUSEINPUT mi; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }

    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

    public static void Key(ushort vk, ushort scan, bool ext, bool down) {
        INPUT[] inp = new INPUT[1];
        inp[0].type = 1;
        inp[0].u.ki.wVk = vk;
        inp[0].u.ki.wScan = scan;
        inp[0].u.ki.dwFlags = 0x0008 | (ext ? 0x0001u : 0u) | (down ? 0u : 0x0002u);
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }

    public static void TapScan(ushort vk, ushort scan, bool ext) {
        Key(vk, scan, ext, true);
        System.Threading.Thread.Sleep(120);
        Key(vk, scan, ext, false);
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
[Fo2BRace]::SetProcessDPIAware() | Out-Null

$p = Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) {
    "FlatOut2 not running, launching cold..." | Add-Content $log
    $p = Start-Process -FilePath 'C:\Games\FlatOut 2\FlatOut2.exe' -WorkingDirectory 'C:\Games\FlatOut 2' -PassThru
    Start-Sleep -Seconds 28
    $p.Refresh()
    if ($p.HasExited) { "EXITED at boot code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
    [Fo2BRace]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 300
    [Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
    [Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
    [Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
    [Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1300
}

"Before: PID=$($p.Id) Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
[Fo2BRace]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300
[Fo2BRace]::Capture("$outDir\00_before.png")

# At SINGLE PLAYER -> CAREER: Right (Quick Race) -> Enter x4 -> Race
[Fo2BRace]::TapScan(0x27, 0x4D, $true); Start-Sleep -Milliseconds 700
[Fo2BRace]::Capture("$outDir\01_qr.png")
[Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2BRace]::Capture("$outDir\02_class.png")
[Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2BRace]::Capture("$outDir\03_track.png")
[Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2BRace]::Capture("$outDir\04_car.png")
[Fo2BRace]::TapScan(0x0D, 0x1C, $false); Start-Sleep -Milliseconds 1200
[Fo2BRace]::Capture("$outDir\05_confirm.png")
[Fo2BRace]::TapScan(0x0D, 0x1C, $false)

for ($s = 5; $s -le 35; $s += 5) {
    Start-Sleep -Seconds 5
    $p.Refresh()
    if ($p.HasExited) {
        "EXITED at +${s}s code=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
        break
    }
    "t=+${s}s Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
    if ($s -in 5, 15, 25, 35) {
        [Fo2BRace]::Capture("$outDir\06_wait_${s}s.png")
    }
    if ($s -eq 25) {
        [Fo2BRace]::Key(0x26, 0x48, $true, $true)
        Start-Sleep -Milliseconds 1800
        [Fo2BRace]::Key(0x26, 0x48, $true, $false)
    }
}
Copy-Item 'C:\Games\FlatOut 2\dxwrapper*.log' $outDir -Force -ErrorAction SilentlyContinue
Get-ChildItem $dumpDir -Filter 'FlatOut2*' | ForEach-Object { Copy-Item $_.FullName $outDir -Force }
if (-not $p.HasExited -and (Test-Path 'C:\elish\fo2_threads.exe')) {
    & C:\elish\fo2_threads.exe | Out-File "$outDir\threads.txt" -Encoding utf8
}
"Done $(Get-Date)" | Add-Content $log
