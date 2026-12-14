Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinUtil {
    [DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, int extra);
    [DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
}
"@
# Send a mouse wiggle and prevent sleep / wake display
[WinUtil]::mouse_event(0x0001, 1, 1, 0, 0);
[WinUtil]::mouse_event(0x0001, 0xFFFFFFFF, 0xFFFFFFFF, 0, 0);
[WinUtil]::SetThreadExecutionState(0x80000002);
Write-Output "Woke display and reset idle timer"
