$out = 'C:\elish\screen_full_now.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue
$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiWin2 {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiWin2]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 500
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_full_now.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$vbs = 'CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_full2.ps1", 0, False'
New-Item -ItemType Directory -Force -Path 'C:\elish' | Out-Null
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_full2.ps1'
$vbs | Set-Content -Encoding ASCII 'C:\elish\cap_full2.vbs'
$act = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B C:\elish\cap_full2.vbs'
Register-ScheduledTask -TaskName 'elish-full-cap' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-full-cap'
for ($i=0; $i -lt 25; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-full-cap' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_full2.ps1','C:\elish\cap_full2.vbs' -Force -ErrorAction SilentlyContinue
if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
