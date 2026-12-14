Write-Host "Setting UBWCEnable = 0 in Class 0002 and 0003..."
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002' -Name 'UBWCEnable' -Value 0 -Type DWord
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003' -Name 'UBWCEnable' -Value 0 -Type DWord

Write-Host "Setting FlushTLBOnEverySubmit = 1 in DxKMD\GRAPHICS..."
Set-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'FlushTLBOnEverySubmit' -Value 1 -Type DWord

Write-Host "Clearing FontCache..."
Stop-Service -Name FontCache -Force -EA SilentlyContinue
Start-Sleep -Milliseconds 500
Remove-Item 'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache\~FontCache-*.dat' -Force -EA SilentlyContinue
Start-Service -Name FontCache -EA SilentlyContinue

Write-Host "Restarting TextInputHost, TabTip, and DWM..."
Stop-Process -Name TextInputHost, TabTip -Force -EA SilentlyContinue
Start-Sleep -Milliseconds 500
Stop-Process -Name dwm -Force -EA SilentlyContinue
Start-Sleep -Seconds 3

# Relaunch TabTip
Write-Host "Re-launching TabTip..."
$ps = @'
Start-Process "C:\Program Files\Common Files\microsoft shared\ink\TabTip.exe" -EA SilentlyContinue
Start-Sleep -Seconds 3

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiUtil {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiUtil]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 500

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_kb_fixed.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_fixed.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_fixed.ps1'
Register-ScheduledTask -TaskName 'elish-cap-fixed' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-cap-fixed'
for ($i=0; $i -lt 25; $i++) { if (Test-Path 'C:\elish\screen_kb_fixed.png') { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-cap-fixed' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_fixed.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\screen_kb_fixed.png') { "OK $((Get-Item 'C:\elish\screen_kb_fixed.png').Length) bytes" } else { 'FAIL_NO_FILE' }
