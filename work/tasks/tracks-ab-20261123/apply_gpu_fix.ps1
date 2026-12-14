# 1. Apply registry fix for Track B
Write-Host "Applying DxKMD registry fixes: UBWCEnable=0, EnableSystemCache=0, EnableSysCacheForGpuhtw=0..."
Set-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -Name 'UBWCEnable' -Value 0
Set-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'EnableSystemCache' -Value 0
Set-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'EnableSysCacheForGpuhtw' -Value 0

# 2. Restart SystemSettings and TextInputHost and dwm
Write-Host "Restarting SystemSettings and DWM..."
Stop-Process -Name SystemSettings, TextInputHost -Force -EA SilentlyContinue
Start-Sleep -Milliseconds 500
Stop-Process -Name dwm -Force -EA SilentlyContinue
Start-Sleep -Seconds 2

# 3. Launch SystemSettings again
$out = 'C:\elish\screen_after_fix.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue

$ps = @'
Start-Process "ms-settings:"
Start-Sleep -Seconds 3

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_after_fix.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_after.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_after.ps1'
Register-ScheduledTask -TaskName 'elish-cap-after' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-cap-after'
for ($i=0; $i -lt 25; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-cap-after' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_after.ps1' -Force -ErrorAction SilentlyContinue
if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
