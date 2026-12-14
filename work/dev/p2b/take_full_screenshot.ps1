$out = 'C:\elish\screen_full_p2b.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue
$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiWin {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
}
"@
[DpiWin]::SetProcessDPIAware() | Out-Null
[DpiWin]::keybd_event(0x5B, 0, 0, [UIntPtr]::Zero)
[DpiWin]::keybd_event(0x5B, 0, 2, [UIntPtr]::Zero)
Start-Sleep -Milliseconds 900
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_full_p2b.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$vbs = 'CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_full.ps1", 0, False'
New-Item -ItemType Directory -Force -Path 'C:\elish' | Out-Null
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_full.ps1'
$vbs | Set-Content -Encoding ASCII 'C:\elish\cap_full.vbs'
$act = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B C:\elish\cap_full.vbs'
Register-ScheduledTask -TaskName 'elish-oneshot-cap' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-oneshot-cap'
for ($i=0; $i -lt 25; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-oneshot-cap' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_full.ps1','C:\elish\cap_full.vbs' -Force -ErrorAction SilentlyContinue
if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
