$out = 'C:\elish\screen_start_p2b.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue
$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiClick {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, int dx, int dy, uint dwData, UIntPtr dwExtraInfo);
}
"@
[DpiClick]::SetProcessDPIAware() | Out-Null
[DpiClick]::SetCursorPos(878, 1555) | Out-Null
Start-Sleep -Milliseconds 100
[DpiClick]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
[DpiClick]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
Start-Sleep -Milliseconds 1000
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_start_p2b.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$vbs = 'CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_start.ps1", 0, False'
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_start.ps1'
$vbs | Set-Content -Encoding ASCII 'C:\elish\cap_start.vbs'
$act = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B C:\elish\cap_start.vbs'
Register-ScheduledTask -TaskName 'elish-oneshot-cap' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-oneshot-cap'
for ($i=0; $i -lt 25; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-oneshot-cap' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_start.ps1','C:\elish\cap_start.vbs' -Force -ErrorAction SilentlyContinue
if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
