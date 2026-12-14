# bench_win_a.ps1
$taskScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinAUtil {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern IntPtr FindWindow(string lpClassName, string lpWindowName);
    [DllImport("user32.dll")] public static extern IntPtr FindWindowEx(IntPtr hwndParent, IntPtr hwndChildAfter, string lpszClass, string lpszWindow);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);

    public const byte VK_LWIN = 0x5B;
    public const byte VK_A = 0x41;
    public const byte VK_ESCAPE = 0x1B;
    public const uint KEYEVENTF_KEYUP = 0x0002;

    public static void PressWinA() {
        keybd_event(VK_LWIN, 0, 0, UIntPtr.Zero);
        keybd_event(VK_A, 0, 0, UIntPtr.Zero);
        keybd_event(VK_A, 0, KEYEVENTF_KEYUP, UIntPtr.Zero);
        keybd_event(VK_LWIN, 0, KEYEVENTF_KEYUP, UIntPtr.Zero);
    }

    public static void PressEsc() {
        keybd_event(VK_ESCAPE, 0, 0, UIntPtr.Zero);
        keybd_event(VK_ESCAPE, 0, KEYEVENTF_KEYUP, UIntPtr.Zero);
    }
}
"@

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[WinAUtil]::SetProcessDPIAware() | Out-Null

$res = [ordered]@{}

# 1. Close any open flyout first
[WinAUtil]::PressEsc()
Start-Sleep -Milliseconds 500

# 2. Measure Win+A invocation
Write-Host "Triggering Win+A..."
$sw = [System.Diagnostics.Stopwatch]::StartNew()
[WinAUtil]::PressWinA()

# Poll for Quick Settings window or ShellHost window
# Class name in Windows 11: "ControlCenterWindow" or "QuickSettings" or "TopLevelWindowForOverflowXamlIsland"
$found = $false
$hw = [IntPtr]::Zero
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 50
    # Try finding ControlCenterWindow
    $hw = [WinAUtil]::FindWindow("ControlCenterWindow", $null)
    if ($hw -ne [IntPtr]::Zero -and [WinAUtil]::IsWindowVisible($hw)) {
        $found = $true
        break
    }
}
$sw.Stop()
$res['WinA_Open_Duration_ms'] = $sw.ElapsedMilliseconds
$res['Window_Found'] = $found
$res['Window_Handle'] = "0x$($hw.ToString('X'))"

# Capture screen showing Quick Settings
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_quicksettings.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()

# 3. Close Quick Settings
$sw.Restart()
[WinAUtil]::PressEsc()
Start-Sleep -Milliseconds 300
$sw.Stop()
$res['WinA_Close_Duration_ms'] = $sw.ElapsedMilliseconds

$res | ConvertTo-Json | Set-Content 'C:\elish\bench_win_a_result.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\run_win_a.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\run_win_a.ps1'
Register-ScheduledTask -TaskName 'elish-win-a' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-win-a'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path 'C:\elish\bench_win_a_result.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-win-a' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\run_win_a.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\bench_win_a_result.json') {
    Get-Content 'C:\elish\bench_win_a_result.json'
} else {
    Write-Host "WIN_A_TIMEOUT"
}
