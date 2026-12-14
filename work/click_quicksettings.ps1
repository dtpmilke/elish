# click_quicksettings.ps1
$taskScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public class MouseClickUtil {
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);

    public const uint MOUSEEVENTF_LEFTDOWN = 0x0002;
    public const uint MOUSEEVENTF_LEFTUP = 0x0004;

    public static void ClickAt(int x, int y) {
        SetCursorPos(x, y);
        mouse_event(MOUSEEVENTF_LEFTDOWN, (uint)x, (uint)y, 0, UIntPtr.Zero);
        mouse_event(MOUSEEVENTF_LEFTUP, (uint)x, (uint)y, 0, UIntPtr.Zero);
    }

    public static void PressEsc() {
        keybd_event(0x1B, 0, 0, UIntPtr.Zero);
        keybd_event(0x1B, 0, 0x0002, UIntPtr.Zero);
    }
}
"@

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[MouseClickUtil]::SetProcessDPIAware() | Out-Null

# Close any open flyout
[MouseClickUtil]::PressEsc()
Start-Sleep -Milliseconds 500

Write-Host "Clicking Quick Settings cluster at (2310, 1550)..."
$sw = [System.Diagnostics.Stopwatch]::StartNew()
[MouseClickUtil]::ClickAt(2310, 1550)

# Sample pixel color in the Quick Settings area (e.g. x=2300, y=1200)
# Before opening, it is dark desktop (~25, 25, 25).
# When Quick Settings opens, it becomes background card color (~35-50 or higher).
$opened = $false
$openTime = 0
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 50
    $bmp = New-Object System.Drawing.Bitmap 1, 1
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen(2300, 1200, 0, 0, (New-Object System.Drawing.Size 1, 1))
    $px = $bmp.GetPixel(0, 0)
    $g.Dispose(); $bmp.Dispose()
    # Check if color changed from dark desktop
    if ($px.R -gt 35 -or $px.G -gt 35 -or $px.B -gt 35) {
        $opened = $true
        $openTime = $sw.ElapsedMilliseconds
        break
    }
}
$sw.Stop()

# Capture full screen
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmpFull = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$gFull = [System.Drawing.Graphics]::FromImage($bmpFull)
$gFull.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmpFull.Save('C:\elish\qs_click_screen.png', [System.Drawing.Imaging.ImageFormat]::Png)
$gFull.Dispose(); $bmpFull.Dispose()

# Close it
[MouseClickUtil]::PressEsc()

[PSCustomObject]@{
    Clicked = $true
    Opened = $opened
    OpenLatency_ms = $openTime
    Total_ms = $sw.ElapsedMilliseconds
} | ConvertTo-Json | Set-Content 'C:\elish\qs_click_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_qs_click.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_qs_click.ps1'
Register-ScheduledTask -TaskName 'elish-qs-click' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-qs-click'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path 'C:\elish\qs_click_res.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-qs-click' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_qs_click.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\qs_click_res.json') {
    Get-Content 'C:\elish\qs_click_res.json'
}
