# test_ui_elements.ps1
Add-Type -AssemblyName System.Windows.Forms

function Send-KeyCombination($keyCode, $modifiers) {
    # Keybd_event for hardware simulation
    $source = @"
    using System;
    using System.Runtime.InteropServices;
    public class KeySim {
        [DllImport("user32.dll")]
        public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, int dwExtraInfo);
        public const uint KEYEVENTF_KEYUP = 0x0002;
        public const byte VK_LWIN = 0x5B;
        public const byte VK_A = 0x41;
        public const byte VK_N = 0x4E;
        public const byte VK_I = 0x49;
        public const byte VK_E = 0x45;
        public const byte VK_S = 0x53;
        public const byte VK_ESCAPE = 0x1B;
    }
"@
    Add-Type -TypeDefinition $source -ErrorAction SilentlyContinue
}

# Measure Win+A (Quick Settings)
Write-Host "Testing Win+A (Quick Settings)..."
$sw = [System.Diagnostics.Stopwatch]::StartNew()
[KeySim]::keybd_event([KeySim]::VK_LWIN, 0, 0, 0)
[KeySim]::keybd_event([KeySim]::VK_A, 0, 0, 0)
[KeySim]::keybd_event([KeySim]::VK_A, 0, [KeySim]::KEYEVENTF_KEYUP, 0)
[KeySim]::keybd_event([KeySim]::VK_LWIN, 0, [KeySim]::KEYEVENTF_KEYUP, 0)

# Wait for Quick Settings window to appear
$found = $false
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 100
    $p = Get-Process -Name "ShellHost" -ErrorAction SilentlyContinue
    # Or check foreground window / UI Automation
    $fg = (Get-Process | Where-Object { $_.MainWindowTitle -match 'Quick Settings|Быстрые' }).Count
    if ($fg -gt 0) {
        $found = $true
        break
    }
}
$sw.Stop()
Write-Host "Win+A elapsed: $($sw.ElapsedMilliseconds) ms"

Start-Sleep -Seconds 2
# Close with ESC
[KeySim]::keybd_event([KeySim]::VK_ESCAPE, 0, 0, 0)
[KeySim]::keybd_event([KeySim]::VK_ESCAPE, 0, [KeySim]::KEYEVENTF_KEYUP, 0)

Write-Host "Done testing UI elements."
