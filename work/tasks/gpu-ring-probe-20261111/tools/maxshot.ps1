# maxshot.ps1 - разворачивает окно Диспетчера задач на весь экран и снимает экран -> C:\elish\gpu\screen-max.png ; лог C:\elish\gpu\maxshot.log
$logf = 'C:\elish\gpu\maxshot.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
try {
  Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
  Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class FW2 { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n); }
'@
  $tm = Get-Process Taskmgr -ErrorAction Stop | Select-Object -First 1
  [FW2]::ShowWindow($tm.MainWindowHandle, 3) | Out-Null   # SW_MAXIMIZE
  [FW2]::SetForegroundWindow($tm.MainWindowHandle) | Out-Null
  Log "maximized"
  Start-Sleep -Seconds 4
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size); $g.Dispose()
  $bmp.Save('C:\elish\gpu\screen-max.png', [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  Log ("saved screen-max.png " + $b.Width + "x" + $b.Height)
} catch { Log ("EXC: " + $_.Exception.Message) }
