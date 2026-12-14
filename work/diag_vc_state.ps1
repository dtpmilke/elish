$vcDir = "C:\Games\GTAVC\GTA Vice City"
Write-Host "=== 1. Running GTA processes ==="
Get-Process | Where-Object { $_.ProcessName -like '*gta*' -or $_.ProcessName -like '*vc*' } | Format-Table Id, ProcessName, CPU, WorkingSet64, MainWindowTitle, Responding -AutoSize

Write-Host "=== 2. Files in $vcDir ==="
Get-ChildItem $vcDir -Force | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize

Write-Host "=== 3. Files in $vcDir\scripts ==="
if (Test-Path "$vcDir\scripts") {
    Get-ChildItem "$vcDir\scripts" -Force | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
} else {
    Write-Host "No scripts dir"
}

Write-Host "=== 4. User Files (gta_vc.set) ==="
$userFiles = "C:\Users\user\Documents\GTA Vice City User Files"
if (Test-Path $userFiles) {
    Get-ChildItem $userFiles -Force | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
} else {
    Write-Host "No $userFiles"
}

Write-Host "=== 5. AppCompatFlags Layers ==="
reg query "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" 2>&1
reg query "HKLM\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" 2>&1

Write-Host "=== 6. INI contents ==="
foreach ($f in @("$vcDir\scripts\GTAVC.WidescreenFix.ini", "$vcDir\SilentPatchVC.ini", "$vcDir\scripts\SilentPatchVC.ini", "$vcDir\scripts\global.ini", "$vcDir\d3d8.ini")) {
    if (Test-Path $f) {
        Write-Host "--- $f ---"
        Get-Content $f | Select-Object -First 60
    }
}

Write-Host "=== 7. Recent App Crash Events ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddHours(-2)} -MaxEvents 10 -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Host "$($_.TimeCreated) [$($_.ProviderName)] $($_.Message.Substring(0, [Math]::Min(400, $_.Message.Length)))"
    Write-Host "---"
}

Write-Host "=== 8. Display Modes (unique WxH) ==="
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
public class DispModes {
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
    [DllImport("user32.dll", CharSet = CharSet.Ansi)]
    public static extern bool EnumDisplaySettings(string deviceName, int modeNum, ref DEVMODE devMode);
    public static List<string> List() {
        var set = new HashSet<string>();
        DEVMODE dm = new DEVMODE();
        dm.dmSize = (short)Marshal.SizeOf(dm);
        int i = 0;
        while (EnumDisplaySettings(null, i++, ref dm)) {
            set.Add(dm.dmPelsWidth + "x" + dm.dmPelsHeight + "x" + dm.dmBitsPerPel + "@" + dm.dmDisplayFrequency);
        }
        var res = new List<string>(set);
        res.Sort();
        return res;
    }
}
"@
[DispModes]::List() -join ", "
