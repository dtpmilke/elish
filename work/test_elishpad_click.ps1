Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class MouseTap {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, IntPtr dwExtraInfo);
    public static void Tap(int x, int y, int waitMs) {
        SetCursorPos(x, y);
        System.Threading.Thread.Sleep(50);
        mouse_event(2, 0, 0, 0, IntPtr.Zero);
        System.Threading.Thread.Sleep(140);
        mouse_event(4, 0, 0, 0, IntPtr.Zero);
        System.Threading.Thread.Sleep(waitMs);
    }
}
"@
[MouseTap]::SetProcessDPIAware() | Out-Null
[MouseTap]::Tap(153, 112, 800) # ESC
[MouseTap]::Tap(396, 112, 800) # ENT
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\cap_live.ps1
