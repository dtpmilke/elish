# test_all_ui_interactive.ps1
$taskScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class UIInvoker {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", SetLastError=true, CharSet=CharSet.Auto)]
    public static extern int GetWindowText(IntPtr hWnd, System.Text.StringBuilder lpString, int nMaxCount);

    public const byte VK_LWIN = 0x5B;
    public const byte VK_A = 0x41;
    public const byte VK_N = 0x4E;
    public const byte VK_I = 0x49;
    public const byte VK_ESCAPE = 0x1B;

    public static void PressWinKey(byte key) {
        keybd_event(VK_LWIN, 0, 0, UIntPtr.Zero);
        keybd_event(key, 0, 0, UIntPtr.Zero);
        keybd_event(key, 0, 0x0002, UIntPtr.Zero);
        keybd_event(VK_LWIN, 0, 0x0002, UIntPtr.Zero);
    }
    public static void PressEsc() {
        keybd_event(VK_ESCAPE, 0, 0, UIntPtr.Zero);
        keybd_event(VK_ESCAPE, 0, 0x0002, UIntPtr.Zero);
    }
    public static string GetFg() {
        IntPtr hWnd = GetForegroundWindow();
        System.Text.StringBuilder sb = new System.Text.StringBuilder(256);
        GetWindowText(hWnd, sb, 256);
        return sb.ToString();
    }
}
"@

$results = [ordered]@{}

# 1. Quick Settings
$sw1 = [System.Diagnostics.Stopwatch]::StartNew()
[UIInvoker]::PressWinKey(0x41)
Start-Sleep -Milliseconds 250
[UIInvoker]::PressEsc()
$sw1.Stop()
$results['QuickSettings_ms'] = $sw1.ElapsedMilliseconds

Start-Sleep -Milliseconds 500

# 2. Start Menu
$sw2 = [System.Diagnostics.Stopwatch]::StartNew()
[UIInvoker]::PressWinKey(0x5B)
Start-Sleep -Milliseconds 200
[UIInvoker]::PressEsc()
$sw2.Stop()
$results['StartMenu_ms'] = $sw2.ElapsedMilliseconds

Start-Sleep -Milliseconds 500

# 3. Notification Center
$sw3 = [System.Diagnostics.Stopwatch]::StartNew()
[UIInvoker]::PressWinKey(0x4E)
Start-Sleep -Milliseconds 250
[UIInvoker]::PressEsc()
$sw3.Stop()
$results['NotificationCenter_ms'] = $sw3.ElapsedMilliseconds

Start-Sleep -Milliseconds 500

# 4. Settings (cold start)
$sw4 = [System.Diagnostics.Stopwatch]::StartNew()
$p = Start-Process "ms-settings:" -PassThru
$opened = $false
for ($i=0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 100
    if ([UIInvoker]::GetFg() -match 'Settings|Параметры') {
        $opened = $true
        break
    }
}
$sw4.Stop()
$results['SettingsApp_ms'] = $sw4.ElapsedMilliseconds
$results['SettingsApp_Opened'] = $opened

Start-Sleep -Seconds 1
Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue

$results | ConvertTo-Json | Set-Content 'C:\elish\ui_bench_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_ui_bench.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_ui_bench.ps1'
Register-ScheduledTask -TaskName 'elish-ui-bench' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-ui-bench'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path 'C:\elish\ui_bench_res.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-ui-bench' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_ui_bench.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\ui_bench_res.json') {
    Get-Content 'C:\elish\ui_bench_res.json'
}
