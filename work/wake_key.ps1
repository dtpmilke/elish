Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinUtil {
    [DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, int extra);
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, int dwExtraInfo);
    [DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
}
"@
# Send keybd press (Shift: 0x10 or Space: 0x20)
[WinUtil]::keybd_event(0x10, 0, 0, 0);
[WinUtil]::keybd_event(0x10, 0, 2, 0);
[WinUtil]::mouse_event(0x0001, 10, 10, 0, 0);
[WinUtil]::mouse_event(0x0001, 0xFFFFFFF6, 0xFFFFFFF6, 0, 0);
[WinUtil]::SetThreadExecutionState(0x80000002);
Write-Output "Sent Shift keybd event and mouse event to Session 1"
