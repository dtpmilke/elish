# test_play_video.ps1
$taskScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class InputUtil {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, int dwExtraInfo);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, int dwExtraInfo);
    public const uint MOUSEEVENTF_LEFTDOWN = 0x0002;
    public const uint MOUSEEVENTF_LEFTUP = 0x0004;

    public static void Click(int x, int y) {
        SetCursorPos(x, y);
        System.Threading.Thread.Sleep(100);
        mouse_event(MOUSEEVENTF_LEFTDOWN, (uint)x, (uint)y, 0, 0);
        System.Threading.Thread.Sleep(50);
        mouse_event(MOUSEEVENTF_LEFTUP, (uint)x, (uint)y, 0, 0);
    }

    public static void PressSpace() {
        keybd_event(0x20, 0, 0, 0);
        System.Threading.Thread.Sleep(50);
        keybd_event(0x20, 0, 2, 0);
    }
}
"@
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[InputUtil]::SetProcessDPIAware() | Out-Null

# 1. Close the restore bubble (X is around 2480, 130)
[InputUtil]::Click(2480, 130)
Start-Sleep -Milliseconds 500

# 2. Click video center to focus and play (around 908, 490)
[InputUtil]::Click(908, 490)
Start-Sleep -Seconds 1

# 3. Capture motion
$cropX = 500
$cropY = 350
$cropW = 800
$cropH = 400

function Get-VideoCrop() {
    $bmp = New-Object System.Drawing.Bitmap $cropW, $cropH
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($cropX, $cropY, 0, 0, (New-Object System.Drawing.Size $cropW, $cropH))
    $g.Dispose()
    return $bmp
}

$bmp1 = Get-VideoCrop
Start-Sleep -Seconds 2
$bmp2 = Get-VideoCrop

$diffs = 0
for ($x = 40; $x -lt $cropW; $x += 40) {
    for ($y = 40; $y -lt $cropH; $y += 40) {
        $p1 = $bmp1.GetPixel($x, $y)
        $p2 = $bmp2.GetPixel($x, $y)
        if ([math]::Abs($p1.R - $p2.R) -gt 5 -or [math]::Abs($p1.G - $p2.G) -gt 5 -or [math]::Abs($p1.B - $p2.B) -gt 5) {
            $diffs++
        }
    }
}
$bmp1.Dispose(); $bmp2.Dispose()

[PSCustomObject]@{
    DiffSamples = $diffs
    TotalSamples = 180
    VideoMoving = ($diffs -gt 15)
} | ConvertTo-Json | Set-Content 'C:\elish\play_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_play.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_play.ps1'
Register-ScheduledTask -TaskName 'elish-play' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-play'

for ($i=0; $i -lt 15; $i++) {
    if (Test-Path 'C:\elish\play_res.json') { break }
    Start-Sleep -Milliseconds 500
}

Get-Content 'C:\elish\play_res.json'
Unregister-ScheduledTask -TaskName 'elish-play' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_play.ps1' -Force -ErrorAction SilentlyContinue
