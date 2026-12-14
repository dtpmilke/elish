$ErrorActionPreference = 'Continue'

# 1. Create C:\elish\set_res.ps1 helper (switches display resolution cleanly via ChangeDisplaySettings)
$resHelper = @'
param([int]$W, [int]$H)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DispSwitch {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)]
    public struct DEVMODE {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmDeviceName;
        public short dmSpecVersion; public short dmDriverVersion; public short dmSize; public short dmDriverExtra;
        public int dmFields; public int dmPositionX; public int dmPositionY; public int dmDisplayOrientation;
        public int dmDisplayFixedOutput; public short dmColor; public short dmDuplex; public short dmYResolution;
        public short dmTTOption; public short dmCollate;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmFormName;
        public short dmLogPixels; public int dmBitsPerPel; public int dmPelsWidth; public int dmPelsHeight;
        public int dmDisplayFlags; public int dmDisplayFrequency;
    }
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] public static extern bool EnumDisplaySettings(string dev, int mode, ref DEVMODE dm);
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] public static extern int ChangeDisplaySettings(ref DEVMODE dm, int flags);
    public static int Set(int w, int h) {
        DEVMODE dm = new DEVMODE();
        dm.dmSize = (short)Marshal.SizeOf(dm);
        if (!EnumDisplaySettings(null, -1, ref dm)) return -99;
        dm.dmPelsWidth = w;
        dm.dmPelsHeight = h;
        dm.dmFields = 0x80000 | 0x100000; // DM_PELSWIDTH | DM_PELSHEIGHT
        return ChangeDisplaySettings(ref dm, 0);
    }
}
"@
[DispSwitch]::Set($W, $H) | Out-Null
'@
[IO.File]::WriteAllText("C:\elish\set_res.ps1", $resHelper, [Text.Encoding]::ASCII)

# 2. Create C:\elish\run_fo2_800p.ps1 (switches to 1280x800, runs FlatOut 2, restores 2560x1600 on exit)
$fo2Runner = @'
& C:\elish\set_res.ps1 -W 1280 -H 800
Start-Sleep -Milliseconds 600
try {
    $p = Start-Process -FilePath "C:\Games\FlatOut 2\FlatOut2.exe" -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
    $p.WaitForExit()
} finally {
    & C:\elish\set_res.ps1 -W 2560 -H 1600
}
'@
[IO.File]::WriteAllText("C:\elish\run_fo2_800p.ps1", $fo2Runner, [Text.Encoding]::ASCII)

# 3. Update Desktop shortcut "FlatOut 2.lnk" to use auto-800p launcher (keeping FlatOut2.ico!)
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut("C:\Users\user\Desktop\FlatOut 2.lnk")
$sc.TargetPath = "powershell.exe"
$sc.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\run_fo2_800p.ps1"
$sc.WorkingDirectory = "C:\Games\FlatOut 2"
$sc.IconLocation = "C:\Games\FlatOut 2\FlatOut2.ico,0"
$sc.Save()

# Remove duplicate second FlatOut 2 shortcut if present in Public Desktop
Remove-Item "C:\Users\Public\Desktop\FlatOut 2.lnk" -Force -EA SilentlyContinue
Write-Host "FlatOut 2 auto-800p launcher ready!"
