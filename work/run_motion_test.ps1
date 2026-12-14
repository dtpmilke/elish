# run_motion_test.ps1
$taskScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiUtil {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
Add-Type -AssemblyName System.Drawing
[DpiUtil]::SetProcessDPIAware() | Out-Null

$cropX = 600
$cropY = 300
$cropW = 800
$cropH = 500

function Get-VideoCrop() {
    $bmp = New-Object System.Drawing.Bitmap $cropW, $cropH
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($cropX, $cropY, 0, 0, (New-Object System.Drawing.Size $cropW, $cropH))
    $g.Dispose()
    return $bmp
}

$bmp1 = Get-VideoCrop
Start-Sleep -Seconds 2
$bmp2 = Get-VideoCrop

$diffs = 0
for ($x = 50; $x -lt $cropW; $x += 40) {
    for ($y = 50; $y -lt $cropH; $y += 40) {
        $p1 = $bmp1.GetPixel($x, $y)
        $p2 = $bmp2.GetPixel($x, $y)
        if ([math]::Abs($p1.R - $p2.R) -gt 5 -or [math]::Abs($p1.G - $p2.G) -gt 5 -or [math]::Abs($p1.B - $p2.B) -gt 5) {
            $diffs++
        }
    }
}
$bmp1.Dispose(); $bmp2.Dispose()

[PSCustomObject]@{
    DiffSamples = $diffs
    TotalSamples = 200
    VideoMoving = ($diffs -gt 15)
} | ConvertTo-Json | Set-Content 'C:\elish\motion_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_motion.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_motion.ps1'
Register-ScheduledTask -TaskName 'elish-motion' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-motion'

for ($i=0; $i -lt 20; $i++) {
    if (Test-Path 'C:\elish\motion_res.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-motion' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_motion.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\motion_res.json') {
    Get-Content 'C:\elish\motion_res.json'
}
