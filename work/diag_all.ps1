$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"

Write-Output "=== 1. Running GTA processes ==="
Get-Process | Where-Object { $_.ProcessName -like '*gta*' } | Select-Object Id, ProcessName, CPU, WorkingSet64, MainWindowTitle, Responding | Format-Table -AutoSize

Write-Output "=== 2. Files in $vcDir ==="
Get-ChildItem $vcDir -Force | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize

Write-Output "=== 3. Files in $vcDir\scripts ==="
if (Test-Path "$vcDir\scripts") {
    Get-ChildItem "$vcDir\scripts" -Force | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
}

Write-Output "=== 4. User Files (gta_vc.set) ==="
$userFiles = "C:\Users\user\Documents\GTA Vice City User Files"
if (Test-Path $userFiles) {
    Get-ChildItem $userFiles -Force | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
} else {
    Write-Output "No $userFiles"
}

Write-Output "=== 5. AppCompatFlags ==="
reg query "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" 2>&1

Write-Output "=== 6. INI files ==="
foreach ($f in @("$vcDir\scripts\GTAVC.WidescreenFix.ini", "$vcDir\SilentPatchVC.ini", "$vcDir\scripts\SilentPatchVC.ini", "$vcDir\scripts\global.ini", "$vcDir\d3d8.ini")) {
    if (Test-Path $f) {
        Write-Output "--- $f ---"
        Get-Content $f | Select-Object -First 40
    }
}

Write-Output "=== 7. Recent GTA/App Crashes ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddHours(-2)} -MaxEvents 6 -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output "$($_.TimeCreated) [$($_.ProviderName)] $($_.Message.Substring(0, [Math]::Min(350, $_.Message.Length)))"
    Write-Output "---"
}

Write-Output "=== 8. Display Modes ==="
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

Write-Output "=== 9. USB URS / Type-C Registry & Services ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters" /s 2>&1
reg query "HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM257D" /s 2>&1 | Select-Object -First 40
reg query "HKLM\SYSTEM\CurrentControlSet\Services\urschipidea" /s 2>&1 | Select-Object -First 20
reg query "HKLM\SYSTEM\CurrentControlSet\Services\urssynopsys" /s 2>&1 | Select-Object -First 30
reg query "HKLM\SYSTEM\CurrentControlSet\Services\qcusbtypec" /s 2>&1 | Select-Object -First 30
Get-Service | Where-Object { $_.Name -like '*usb*' -or $_.Name -like '*urs*' -or $_.Name -like '*ucm*' -or $_.Name -like '*typec*' -or $_.Name -like '*pmic*' } | Format-Table Name, Status, StartType -AutoSize
