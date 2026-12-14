Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
$code = 'using System.Runtime.InteropServices; public class DpiCap { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
Add-Type -TypeDefinition $code
[DpiCap]::SetProcessDPIAware() | Out-Null
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save("C:\elish\screen_now.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
