# shot.ps1 - снимок основного экрана (то, что собрал DWM) из интерактивной сессии -> C:\elish\gpu\screen.png ; лог C:\elish\gpu\shot.log
$logf = 'C:\elish\gpu\shot.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
try {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  Add-Type -Namespace W -Name Dpi -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
  [void][W.Dpi]::SetProcessDPIAware()   # иначе при 200% снимается только левая верхняя четверть
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  Log ("virtual screen: " + $b.Width + "x" + $b.Height + " at " + $b.X + "," + $b.Y)
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size)
  $g.Dispose()
  # статистика: не однотонный ли кадр
  $step = 64; $vals = @{}
  for ($y = 0; $y -lt $bmp.Height; $y += $step) { for ($x = 0; $x -lt $bmp.Width; $x += $step) { $vals[$bmp.GetPixel($x, $y).ToArgb()] = 1 } }
  Log ("distinct sampled colors: " + $vals.Count)
  $bmp.Save('C:\elish\gpu\screen.png', [System.Drawing.Imaging.ImageFormat]::Png)
  $bmp.Dispose()
  Log "saved C:\elish\gpu\screen.png"
} catch { Log ("EXC: " + $_.Exception.Message) }
