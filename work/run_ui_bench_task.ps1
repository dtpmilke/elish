# run_ui_bench_task.ps1

$outJson = 'C:\elish\bench_ui_res.json'
$outPng = 'C:\elish\bench_ui_screen.png'
Remove-Item $outJson, $outPng -Force -ErrorAction SilentlyContinue

$taskScript = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

$res = [ordered]@{}

# Test Start Menu
$sw = [System.Diagnostics.Stopwatch]::StartNew()
[System.Windows.Forms.SendKeys]::SendWait("^{ESC}")
Start-Sleep -Milliseconds 600
$sw.Stop()
$res['Start_Menu_Open_ms'] = $sw.ElapsedMilliseconds

# Capture Start menu on screen
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiBench {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiBench]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 200

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\bench_ui_screen.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()

# Close Start Menu
$sw.Restart()
[System.Windows.Forms.SendKeys]::SendWait("^{ESC}")
Start-Sleep -Milliseconds 300
$sw.Stop()
$res['Start_Menu_Close_ms'] = $sw.ElapsedMilliseconds

$res | ConvertTo-Json | Set-Content 'C:\elish\bench_ui_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_ui_bench.ps1'

$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_ui_bench.ps1'
Register-ScheduledTask -TaskName 'elish-ui-bench' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-ui-bench'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path $outJson) { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-ui-bench' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_ui_bench.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path $outJson) {
    Get-Content $outJson
} else {
    Write-Host "BENCH_TIMEOUT"
}
