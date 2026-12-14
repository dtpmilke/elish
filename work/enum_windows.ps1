Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;

public class WinDetector {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    [DllImport("user32.dll")]
    public static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);

    [DllImport("user32.dll", CharSet = CharSet.Auto, SetLastError = true)]
    public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);

    [DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
    public static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);

    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);

    [DllImport("user32.dll", CharSet = CharSet.Auto)]
    public static extern bool PostMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);

    [DllImport("user32.dll")]
    public static extern bool DestroyWindow(IntPtr hWnd);

    public static void FindAndKillTarget() {
        EnumWindows((hWnd, lParam) => {
            StringBuilder title = new StringBuilder(256);
            GetWindowText(hWnd, title, 256);
            string titleStr = title.ToString();
            
            if (titleStr.Contains("gta") || titleStr.Contains("Ошибка") || titleStr.Contains("ошибка")) {
                uint pid = 0;
                GetWindowThreadProcessId(hWnd, out pid);
                StringBuilder cls = new StringBuilder(256);
                GetClassName(hWnd, cls, 256);
                Console.WriteLine("FOUND: HWND=" + hWnd + " Title=" + titleStr + " Class=" + cls + " PID=" + pid);
                
                // Try WM_SYSCOMMAND SC_CLOSE (0x0112, 0xF060)
                PostMessage(hWnd, 0x0112, (IntPtr)0xF060, IntPtr.Zero);
                // Try WM_CLOSE (0x0010)
                PostMessage(hWnd, 0x0010, IntPtr.Zero, IntPtr.Zero);
                // Try WM_COMMAND IDOK (0x0111, 1)
                PostMessage(hWnd, 0x0111, (IntPtr)1, IntPtr.Zero);
            }
            return true;
        }, IntPtr.Zero);
    }
}
"@

[WinDetector]::FindAndKillTarget()
