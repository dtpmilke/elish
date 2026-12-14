$taskScript = @'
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
$bmp.Save("C:\elish\screen_p2i_live.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_ss.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_ss.ps1'
Register-ScheduledTask -TaskName 'elish-ss-now' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-ss-now'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'elish-ss-now' -Confirm:$false -ErrorAction SilentlyContinue
