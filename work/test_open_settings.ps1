# test_open_settings.ps1
$outJson = 'C:\elish\settings_open_res.json'
$outPng = 'C:\elish\settings_screen.png'
Remove-Item $outJson, $outPng -Force -ErrorAction SilentlyContinue

$taskScript = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

$res = [ordered]@{}
$sw = [System.Diagnostics.Stopwatch]::StartNew()

# Launch Settings
Start-Process "ms-settings:"
for ($i=0; $i -lt 30; $i++) {
    $p = Get-Process SystemSettings -ErrorAction SilentlyContinue
    if ($p -and $p.MainWindowHandle -ne 0) {
        break
    }
    Start-Sleep -Milliseconds 100
}
$sw.Stop()
$res['Settings_Visible_ms'] = $sw.ElapsedMilliseconds

# Wait 500ms for full render
Start-Sleep -Milliseconds 500

# Capture high-DPI
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiSet {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiSet]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 100

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\settings_screen.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()

# Close Settings
$sw.Restart()
Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue
$sw.Stop()
$res['Settings_Close_ms'] = $sw.ElapsedMilliseconds

$res | ConvertTo-Json | Set-Content 'C:\elish\settings_open_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_open_settings.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_open_settings.ps1'
Register-ScheduledTask -TaskName 'elish-open-settings' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-open-settings'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path $outJson) { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-open-settings' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_open_settings.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path $outJson) {
    Get-Content $outJson
}
