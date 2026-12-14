Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class KeyVk {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    public static void Tap(byte vk, byte scan, int waitMs) {
        keybd_event(vk, scan, 0, UIntPtr.Zero);
        System.Threading.Thread.Sleep(100);
        keybd_event(vk, scan, 2, UIntPtr.Zero);
        System.Threading.Thread.Sleep(waitMs);
    }
}
"@
$fo = Get-Process FlatOut2 -EA SilentlyContinue | Select-Object -First 1
if ($fo -and $fo.MainWindowHandle -ne 0) { [KeyVk]::SetForegroundWindow($fo.MainWindowHandle) | Out-Null; Start-Sleep -Milliseconds 300 }
# In LOBBY: 4x Right to Race flag, Enter!
[KeyVk]::Tap(0x27, 0x4D, 300)
[KeyVk]::Tap(0x27, 0x4D, 300)
[KeyVk]::Tap(0x27, 0x4D, 300)
[KeyVk]::Tap(0x27, 0x4D, 300)
[KeyVk]::Tap(0x0D, 0x1C, 800)
Start-Sleep -Seconds 14
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\cap_live.ps1
