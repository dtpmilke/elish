$out = 'C:\elish\screen_winx_noubwc.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue
$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiWinX {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
}
"@
[DpiWinX]::SetProcessDPIAware() | Out-Null
for ($k=0; $k -lt 5; $k++) {
    # Open Win+X
    [DpiWinX]::keybd_event(0x5B, 0, 0, [UIntPtr]::Zero)
    [DpiWinX]::keybd_event(0x58, 0, 0, [UIntPtr]::Zero)
    [DpiWinX]::keybd_event(0x58, 0, 2, [UIntPtr]::Zero)
    [DpiWinX]::keybd_event(0x5B, 0, 2, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 600
    if ($k -lt 4) {
        [DpiWinX]::keybd_event(0x1B, 0, 0, [UIntPtr]::Zero)
        [DpiWinX]::keybd_event(0x1B, 0, 2, [UIntPtr]::Zero)
        Start-Sleep -Milliseconds 400
    }
}
Start-Sleep -Milliseconds 500
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_winx_noubwc.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$vbs = 'CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_winx.ps1", 0, False'
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_winx.ps1'
$vbs | Set-Content -Encoding ASCII 'C:\elish\cap_winx.vbs'
$act = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B C:\elish\cap_winx.vbs'
Register-ScheduledTask -TaskName 'elish-oneshot-cap' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-oneshot-cap'
for ($i=0; $i -lt 30; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-oneshot-cap' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_winx.ps1','C:\elish\cap_winx.vbs' -Force -ErrorAction SilentlyContinue
if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
