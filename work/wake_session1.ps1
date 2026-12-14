$code = @"
using System;
using System.Runtime.InteropServices;

public class DispWake {
    private const int HWND_BROADCAST = 0xFFFF;
    private const int WM_SYSCOMMAND = 0x0112;
    private const int SC_MONITORPOWER = 0xF170;

    [DllImport("user32.dll")]
    public static extern IntPtr SendMessage(IntPtr hWnd, int Msg, IntPtr wParam, IntPtr lParam);

    [DllImport("user32.dll")]
    public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, int extra);

    [DllImport("user32.dll")]
    public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);

    public static void Wake() {
        // Send Monitor Power ON to all windows in this session
        SendMessage((IntPtr)HWND_BROADCAST, WM_SYSCOMMAND, (IntPtr)SC_MONITORPOWER, (IntPtr)(-1));
        // Move mouse
        mouse_event(0x0001, 10, 10, 0, 0);
        mouse_event(0x0001, 0xFFFFFFF6, 0xFFFFFFF6, 0, 0);
        // Press Shift
        keybd_event(0x10, 0, 0, UIntPtr.Zero);
        System.Threading.Thread.Sleep(50);
        keybd_event(0x10, 0, 2, UIntPtr.Zero);
    }
}
"@

Add-Type -TypeDefinition $code -Language CSharp
[DispWake]::Wake()
Write-Output "DispWake executed in Session 1"
