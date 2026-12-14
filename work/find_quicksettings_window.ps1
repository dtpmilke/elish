# find_quicksettings_window.ps1
$taskScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public class WinEnum {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder strText, int maxCount);
    [DllImport("user32.dll")] public static extern int GetClassName(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);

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

# Helper to get all visible windows
function Get-VisibleWindows {
    $wins = [System.Collections.Generic.List[PSCustomObject]]::new()
    [WinEnum]::EnumWindows({
        param($hWnd, $lParam)
        if ([WinEnum]::IsWindowVisible($hWnd)) {
            $sbText = [System.Text.StringBuilder]::new(256)
            $sbClass = [System.Text.StringBuilder]::new(256)
            [WinEnum]::GetWindowText($hWnd, $sbText, 256) | Out-Null
            [WinEnum]::GetClassName($hWnd, $sbClass, 256) | Out-Null
            $pidVal = 0
            [WinEnum]::GetWindowThreadProcessId($hWnd, [ref]$pidVal) | Out-Null
            $wins.Add([PSCustomObject]@{
                Handle = "0x$($hWnd.ToString('X'))"
                Class = $sbClass.ToString()
                Title = $sbText.ToString()
                PID = $pidVal
            })
        }
        return $true
    }, [IntPtr]::Zero) | Out-Null
    return $wins
}

[WinEnum]::PressEsc()
Start-Sleep -Milliseconds 400
$before = Get-VisibleWindows

# Trigger Win+A
Write-Host "Triggering Win+A..."
$sw = [System.Diagnostics.Stopwatch]::StartNew()
[WinEnum]::PressWinA()

# Wait 200ms
Start-Sleep -Milliseconds 300
$after = Get-VisibleWindows
$sw.Stop()

# Compare windows
$diff = $after | Where-Object { $a = $_; -not ($before | Where-Object { $_.Handle -eq $a.Handle }) }

[PSCustomObject]@{
    Duration_ms = $sw.ElapsedMilliseconds
    NewWindows = $diff
} | ConvertTo-Json -Depth 4 | Set-Content 'C:\elish\qs_win_diff.json'

[WinEnum]::PressEsc()
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\run_find_qs.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\run_find_qs.ps1'
Register-ScheduledTask -TaskName 'elish-find-qs' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-find-qs'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path 'C:\elish\qs_win_diff.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-find-qs' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\run_find_qs.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\qs_win_diff.json') {
    Get-Content 'C:\elish\qs_win_diff.json'
}
