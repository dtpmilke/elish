$ErrorActionPreference = 'Continue'
# Query USB Root Hub ports via DeviceIoControl (IOCTL_USB_GET_NODE_INFORMATION & IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class UsbHubProbe {
    [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
    static extern IntPtr CreateFile(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool DeviceIoControl(IntPtr h, uint ioctl, byte[] inBuf, int inLen, byte[] outBuf, int outLen, out int ret, IntPtr ov);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);

    public static void Probe(string path) {
        IntPtr h = CreateFile(path, 0x40000000 | 0x80000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero);
        if (h == (IntPtr)(-1)) { Console.WriteLine("Open failed: " + Marshal.GetLastWin32Error()); return; }
        byte[] info = new byte[76];
        int ret;
        // IOCTL_USB_GET_NODE_INFORMATION = 0x220408
        if (DeviceIoControl(h, 0x220408, info, info.Length, info, info.Length, out ret, IntPtr.Zero)) {
            int numPorts = info[6];
            Console.WriteLine("Hub opened! NumberOfPorts = " + numPorts);
            for (int p = 1; p <= numPorts; p++) {
                byte[] conn = new byte[128];
                BitConverter.GetBytes(p).CopyTo(conn, 0);
                // IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX = 0x220448
                if (DeviceIoControl(h, 0x220448, conn, conn.Length, conn, conn.Length, out ret, IntPtr.Zero)) {
                    byte speed = conn[24];
                    int status = BitConverter.ToInt32(conn, 31);
                    Console.WriteLine(string.Format("  Port {0}: ConnectionStatus={1} Speed={2}", p, status, speed));
                } else {
                    Console.WriteLine("  Port " + p + " ioctl err=" + Marshal.GetLastWin32Error());
                }
            }
        } else {
            Console.WriteLine("GET_NODE_INFO failed: " + Marshal.GetLastWin32Error());
        }
        CloseHandle(h);
    }
}
"@

# Find symbolic link of USB\ROOT_HUB30
$hub = Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses\{f18a0e88-c30c-11d0-8815-00a0c906bed8}" -EA SilentlyContinue |
    Where-Object { $_.PSChildName -like '*ROOT_HUB30*39CC6B5E*' } | Select-Object -First 1
if ($hub) {
    $sym = $hub.PSChildName -replace '^##\?#', '\\?\'
    Write-Host "Hub path: $sym"
    [UsbHubProbe]::Probe($sym)
} else {
    Write-Host "Hub interface not found in DeviceClasses"
}
