# check_video_motion.ps1
$cropX = 600
$cropY = 300
$cropW = 800
$cropH = 500

Add-Type -AssemblyName System.Drawing
[MouseClickUtil]::SetProcessDPIAware() | Out-Null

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

# Compare 100 sample pixels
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
$bmp1.Dispose()
$bmp2.Dispose()

[PSCustomObject]@{
    DiffSamples = $diffs
    TotalSamples = 200
    VideoMoving = ($diffs -gt 15)
} | ConvertTo-Json | Write-Host
