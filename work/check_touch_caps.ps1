Write-Host "=== Touch / Digitizer devices ==="
Get-PnpDevice | Where-Object { 
    $_.FriendlyName -like "*touch*" -or 
    $_.FriendlyName -like "*screen*" -or 
    $_.Class -eq "HIDClass" 
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize

Write-Host "=== Pointer Device capabilities ==="
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class User32 {
    [DllImport("user32.dll")]
    public static extern int GetSystemMetrics(int nIndex);
}
"@
$touch = [User32]::GetSystemMetrics(94) # SM_DIGITIZER
Write-Host "SM_DIGITIZER value: $touch"
$maxTouches = [User32]::GetSystemMetrics(95) # SM_MAXIMUMTOUCHES
Write-Host "SM_MAXIMUMTOUCHES: $maxTouches"
