$src = @"
using System;
using System.Runtime.InteropServices;
public class DispWake {
    [DllImport("user32.dll")]
    public static extern IntPtr SendMessage(IntPtr hWnd, int Msg, IntPtr wParam, IntPtr lParam);
    public static void Wake() {
        SendMessage((IntPtr)0xffff, 0x0112, (IntPtr)0xf170, (IntPtr)(-1));
    }
}
"@
Add-Type -TypeDefinition $src
[DispWake]::Wake()
'Sent SC_MONITORPOWER -1'
