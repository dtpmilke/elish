Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WinUtil {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern IntPtr FindWindow(string lpClassName, string lpWindowName);
    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll", CharSet = CharSet.Auto)]
    public static extern IntPtr SendMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
}
"@

$hwnd = [WinUtil]::FindWindow($null, "gta-vc.exe - Системная ошибка")
if ($hwnd -ne [IntPtr]::Zero) {
    [uint32]$pid = 0
    [WinUtil]::GetWindowThreadProcessId($hwnd, [ref]$pid)
    Write-Host "Window found: HWND $hwnd, PID $pid"
    # Send WM_CLOSE (0x0010)
    [WinUtil]::SendMessage($hwnd, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
    Write-Host "Sent WM_CLOSE"
} else {
    Write-Host "Window not found by exact title"
}
