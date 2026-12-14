$out = 'C:\elish\screen_user_now.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue

$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiNow {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiNow]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 200

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_user_now.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_now.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_now.ps1'
Register-ScheduledTask -TaskName 'elish-cap-now' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-cap-now'
for ($i=0; $i -lt 25; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-cap-now' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_now.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
