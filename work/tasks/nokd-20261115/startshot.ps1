# startshot.ps1 [-Out name] [-Wait sec] - open Start (Win key), wait, screenshot -> C:\elish\gpu\<Out>.png, close Start (Esc). Log C:\elish\gpu\startshot.log. Read-only except the PNG/log.
param([string]$Out = 'start-1', [int]$Wait = 4)
$logf = 'C:\elish\gpu\startshot.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
try {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class KB { [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }
'@
  [void][KB]::SetProcessDPIAware()
  [KB]::keybd_event(0x5B, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [KB]::keybd_event(0x5B, 0, 2, [UIntPtr]::Zero)
  Log "win key sent"
  Start-Sleep -Seconds $Wait
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size); $g.Dispose()
  $bmp.Save("C:\elish\gpu\$Out.png", [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  Log "saved $Out.png"
  [KB]::keybd_event(0x1B, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [KB]::keybd_event(0x1B, 0, 2, [UIntPtr]::Zero)
  Log "esc sent"
} catch { Log ("EXC: " + $_.Exception.Message) }
