$ErrorActionPreference = 'Continue'
Write-Output "=== Running FlatOut2 ==="
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle, Responding, CPU | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== exp2 files & log ==="
Get-ChildItem 'C:\elish\fo2_exp2' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
Get-Content 'C:\elish\fo2_exp2\exp2.log' -ErrorAction SilentlyContinue | Out-String | Write-Output
Get-Content 'C:\Games\FlatOut 2\dxwrapper*.log' -ErrorAction SilentlyContinue | Select-Object -First 80 | Out-String | Write-Output

Write-Output "=== Enumerated Display Modes (Win32) ==="
$cs = @"
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
public class DispModes {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)]
    public struct DEVMODE {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmDeviceName;
        public short dmSpecVersion, dmDriverVersion, dmSize, dmDriverExtra;
        public int dmFields, dmPositionX, dmPositionY, dmDisplayOrientation, dmDisplayFixedOutput;
        public short dmColor, dmDuplex, dmYResolution, dmTTOption, dmCollate;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmFormName;
        public short dmLogPixels;
        public int dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFlags, dmDisplayFrequency;
    }
    [DllImport("user32.dll", CharSet = CharSet.Ansi)]
    public static extern bool EnumDisplaySettingsA(string dev, int modeNum, ref DEVMODE dm);
    public static void List() {
        DEVMODE dm = new DEVMODE();
        dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE));
        var seen = new HashSet<string>();
        for (int i = 0; EnumDisplaySettingsA(null, i, ref dm); i++) {
            string k = dm.dmPelsWidth + "x" + dm.dmPelsHeight + "x" + dm.dmBitsPerPel + "@" + dm.dmDisplayFrequency;
            if (seen.Add(k)) Console.WriteLine(k);
        }
    }
}
"@
Add-Type -TypeDefinition $cs
[DispModes]::List()
