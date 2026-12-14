$ErrorActionPreference = 'Continue'
Write-Host "=== VERIFYING P2J ON TABLET ==="

# 1. Driver Hash
$dir = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$liveFile = "$dir\qcdxkm8250.sys"
$h = (Get-FileHash $liveFile -Algorithm SHA1).Hash
Write-Host "Active qcdxkm8250.sys SHA1: $h"

# 2. Service status
Get-Service -Name qcdx, elishbl -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType | Format-Table -AutoSize

# 3. Monitor devices
Write-Host "--- Monitors ---"
Get-PnpDevice -Class Monitor | Where-Object { $_.Status -eq 'OK' } | Select-Object Status, FriendlyName, InstanceId | Format-Table -AutoSize

# 4. DeviceClasses for Brightness 2
Write-Host "--- Brightness DeviceClasses ---"
$b2Guid = "{148a3c98-0ecd-465a-b634-b05f195f7739}"
$b2Key = "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses\$b2Guid"
if (Test-Path $b2Key) {
    Write-Host "FOUND GUID_DEVINTERFACE_BRIGHTNESS_2!"
    Get-ChildItem $b2Key | ForEach-Object {
        Write-Host "  Device: $($_.PSChildName)"
    }
} else {
    Write-Host "GUID_DEVINTERFACE_BRIGHTNESS_2 not yet in DeviceClasses"
}

# 5. Open Settings and capture screen
$taskScript = @'
Start-Process "ms-settings:display"
Start-Sleep -Seconds 4
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiUtil {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[DpiUtil]::SetProcessDPIAware() | Out-Null
$bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$bmp.Save("C:\elish\screen_p2j.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_p2j_ss.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_p2j_ss.ps1'
Register-ScheduledTask -TaskName 'elish-p2j-ss' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-p2j-ss'
Start-Sleep -Seconds 6
Unregister-ScheduledTask -TaskName 'elish-p2j-ss' -Confirm:$false -ErrorAction SilentlyContinue

Write-Host "Screenshot captured to C:\elish\screen_p2j.png"
