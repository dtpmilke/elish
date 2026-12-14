Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
Write-Output "VirtualScreen: $($b.Width)x$($b.Height) at $($b.X),$($b.Y)"

$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size)
$g.Dispose()

$step = 64
$vals = @{}
for ($y = 0; $y -lt $bmp.Height; $y += $step) {
    for ($x = 0; $x -lt $bmp.Width; $x += $step) {
        $vals[$bmp.GetPixel($x, $y).ToArgb()] = 1
    }
}
Write-Output "Distinct sampled colors: $($vals.Count)"

$bmp.Save('C:\elish\screen_now.png', [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
Write-Output "Saved C:\elish\screen_now.png"
