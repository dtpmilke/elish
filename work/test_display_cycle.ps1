$ErrorActionPreference = 'Continue'

$code = @"
using System;
using System.Runtime.InteropServices;

public class DispTest {
    private const int HWND_BROADCAST = 0xFFFF;
    private const int WM_SYSCOMMAND = 0x0112;
    private const int SC_MONITORPOWER = 0xF170;

    [DllImport("user32.dll")]
    public static extern IntPtr SendMessage(IntPtr hWnd, int Msg, IntPtr wParam, IntPtr lParam);

    [DllImport("user32.dll")]
    public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, int extra);

    public static void TurnOff() {
        SendMessage((IntPtr)HWND_BROADCAST, WM_SYSCOMMAND, (IntPtr)SC_MONITORPOWER, (IntPtr)2);
    }

    public static void TurnOn() {
        SendMessage((IntPtr)HWND_BROADCAST, WM_SYSCOMMAND, (IntPtr)SC_MONITORPOWER, (IntPtr)(-1));
        mouse_event(0x0001, 1, 1, 0, 0);
        mouse_event(0x0001, 0xFFFFFFFF, 0xFFFFFFFF, 0, 0);
    }
}
"@

Add-Type -TypeDefinition $code -Language CSharp

Write-Host "Turning display OFF for 4 seconds..."
[DispTest]::TurnOff()

Start-Sleep -Seconds 4

Write-Host "Turning display ON..."
[DispTest]::TurnOn()

Start-Sleep -Seconds 2
Write-Host "Cycle complete. Checking screen..."
