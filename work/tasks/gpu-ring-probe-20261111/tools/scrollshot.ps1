# scrollshot.ps1 [-Notches N] [-X x] [-Y y] [-ClickX cx -ClickY cy] [-Out name] - колесо мыши над точкой (опц. клик), затем снимок экрана -> C:\elish\gpu\<Out>.png
param([int]$Notches = 12, [int]$X = 300, [int]$Y = 800, [int]$ClickX = -1, [int]$ClickY = -1, [string]$Out = 'screen-scroll')
$logf = 'C:\elish\gpu\scrollshot.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class MS {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, int data, UIntPtr extra);
}
'@
try {
  [MS]::SetCursorPos($X, $Y) | Out-Null; Start-Sleep -Milliseconds 300
  if ($Notches -ne 0) { for ($i = 0; $i -lt [Math]::Abs($Notches); $i++) { [MS]::mouse_event(0x0800, 0, 0, $(if ($Notches -lt 0) { 120 } else { -120 }), [UIntPtr]::Zero); Start-Sleep -Milliseconds 80 }; Log "wheel x$Notches at $X,$Y" }
  Start-Sleep -Milliseconds 800
  if ($ClickX -ge 0) { [MS]::SetCursorPos($ClickX, $ClickY) | Out-Null; Start-Sleep -Milliseconds 200; [MS]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero); [MS]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero); Log "click at $ClickX,$ClickY"; Start-Sleep -Seconds 2 }
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size); $g.Dispose()
  $bmp.Save("C:\elish\gpu\$Out.png", [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  Log "saved $Out.png"
} catch { Log ("EXC: " + $_.Exception.Message) }
