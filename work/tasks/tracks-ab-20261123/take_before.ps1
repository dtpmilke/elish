$out = 'C:\elish\screen_before.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue
$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_before.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
New-Item -ItemType Directory -Force -Path 'C:\elish' | Out-Null
$ps | Set-Content -Encoding UTF8 'C:\elish\cap_before.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_before.ps1'
Register-ScheduledTask -TaskName 'elish-cap-before' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-cap-before'
for ($i=0; $i -lt 15; $i++) { if (Test-Path $out) { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-cap-before' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_before.ps1' -Force -ErrorAction SilentlyContinue
if (Test-Path $out) { "OK $((Get-Item $out).Length) bytes" } else { 'FAIL_NO_FILE' }
