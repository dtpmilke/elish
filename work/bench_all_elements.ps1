# bench_all_elements.ps1
Add-Type -AssemblyName System.Windows.Forms

$code = @"
using System;
using System.Runtime.InteropServices;
public class WinApi {
    [DllImport("user32.dll")]
    public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, int dwExtraInfo);
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", SetLastError=true, CharSet=CharSet.Auto)]
    public static extern int GetWindowText(IntPtr hWnd, System.Text.StringBuilder lpString, int nMaxCount);
    
    public const uint KEYEVENTF_KEYUP = 0x0002;
    public const byte VK_LWIN = 0x5B;
    public const byte VK_A = 0x41;
    public const byte VK_N = 0x4E;
    public const byte VK_I = 0x49;
    public const byte VK_TAB = 0x09;
    public const byte VK_ESCAPE = 0x1B;
    public const byte VK_CONTROL = 0x11;
}
"@
Add-Type -TypeDefinition $code -ErrorAction SilentlyContinue

function Send-WinCombo([byte]$key) {
    [WinApi]::keybd_event([WinApi]::VK_LWIN, 0, 0, 0)
    [WinApi]::keybd_event($key, 0, 0, 0)
    [WinApi]::keybd_event($key, 0, [WinApi]::KEYEVENTF_KEYUP, 0)
    [WinApi]::keybd_event([WinApi]::VK_LWIN, 0, [WinApi]::KEYEVENTF_KEYUP, 0)
}

function Send-Esc() {
    [WinApi]::keybd_event([WinApi]::VK_ESCAPE, 0, 0, 0)
    [WinApi]::keybd_event([WinApi]::VK_ESCAPE, 0, [WinApi]::KEYEVENTF_KEYUP, 0)
}

function Get-FgTitle() {
    $hwnd = [WinApi]::GetForegroundWindow()
    $sb = New-Object System.Text.StringBuilder 256
    [WinApi]::GetWindowText($hwnd, $sb, 256) | Out-Null
    return $sb.ToString()
}

Write-Host "=== BENCHMARKING UI ELEMENT INVOCATIONS ==="
$logStart = Get-Date

# 1. Quick Settings (Win+A)
Write-Host "`n[1] Testing Win+A (Quick Settings)..."
$sw1 = [System.Diagnostics.Stopwatch]::StartNew()
Send-WinCombo [WinApi]::VK_A
# Wait up to 5s
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 100
    $title = Get-FgTitle
    if ($title -match 'Quick Settings|Быстрые|ControlCenter|Control Center') { break }
}
$sw1.Stop()
Write-Host "Win+A response: $($sw1.ElapsedMilliseconds) ms (Foreground: $(Get-FgTitle))"
Start-Sleep -Milliseconds 1000
Send-Esc
Start-Sleep -Milliseconds 500

# 2. Notification Center (Win+N)
Write-Host "`n[2] Testing Win+N (Notifications/Calendar)..."
$sw2 = [System.Diagnostics.Stopwatch]::StartNew()
Send-WinCombo [WinApi]::VK_N
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 100
    $title = Get-FgTitle
    if ($title -match 'Notification|Уведомл|Calendar|Календарь') { break }
}
$sw2.Stop()
Write-Host "Win+N response: $($sw2.ElapsedMilliseconds) ms (Foreground: $(Get-FgTitle))"
Start-Sleep -Milliseconds 1000
Send-Esc
Start-Sleep -Milliseconds 500

# 3. Start Menu (Win key)
Write-Host "`n[3] Testing Win (Start Menu)..."
$sw3 = [System.Diagnostics.Stopwatch]::StartNew()
[WinApi]::keybd_event([WinApi]::VK_LWIN, 0, 0, 0)
[WinApi]::keybd_event([WinApi]::VK_LWIN, 0, [WinApi]::KEYEVENTF_KEYUP, 0)
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 100
    $title = Get-FgTitle
    if ($title -match 'Start|Пуск') { break }
}
$sw3.Stop()
Write-Host "Start menu response: $($sw3.ElapsedMilliseconds) ms (Foreground: $(Get-FgTitle))"
Start-Sleep -Milliseconds 1000
Send-Esc
Start-Sleep -Milliseconds 500

# 4. Settings (ms-settings:)
Write-Host "`n[4] Testing ms-settings: (Settings app cold launch)..."
$sw4 = [System.Diagnostics.Stopwatch]::StartNew()
Start-Process "ms-settings:"
for ($i = 0; $i -lt 80; $i++) {
    Start-Sleep -Milliseconds 100
    $title = Get-FgTitle
    if ($title -match 'Settings|Параметры') { break }
}
$sw4.Stop()
Write-Host "Settings launch response: $($sw4.ElapsedMilliseconds) ms (Foreground: $(Get-FgTitle))"
Start-Sleep -Milliseconds 1000
Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue

# Check events during this bench
Write-Host "`n=== EVENTS DURING BENCHMARK ==="
$evs = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$logStart} -ErrorAction SilentlyContinue
if ($evs) {
    $evs | Format-Table TimeCreated, Id, ProviderName, LevelDisplayName, Message -AutoSize | Out-String | Write-Host
} else {
    Write-Host "No System events logged during test."
}
