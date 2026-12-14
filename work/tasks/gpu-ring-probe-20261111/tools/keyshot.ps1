# keyshot.ps1 [-Keys '{END}'] [-Out name] - фокус на окно Диспетчера задач, SendKeys, снимок экрана -> C:\elish\gpu\<Out>.png ; лог C:\elish\gpu\keyshot.log
param([string]$Keys = '{END}', [string]$Out = 'screen-keys')
$logf = 'C:\elish\gpu\keyshot.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
try {
  Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
  Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class FW { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n); }
'@
  $tm = Get-Process Taskmgr -ErrorAction Stop | Select-Object -First 1
  [FW]::ShowWindow($tm.MainWindowHandle, 9) | Out-Null
  [FW]::SetForegroundWindow($tm.MainWindowHandle) | Out-Null
  Start-Sleep -Milliseconds 700
  $root = [System.Windows.Automation.AutomationElement]::RootElement
  $win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $tm.Id)))
  # список слева-справа: найти элементы типа ListItem и сфокусировать первый
  $li = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::ListItem)))
  Log ("ListItems: " + $li.Count)
  $names = @(); foreach ($e in $li) { $names += ($e.Current.Name -replace "`r|`n", ' ') }
  Log ("names: " + (($names | Select-Object -First 30) -join ' | '))
  $cpu = $li | Where-Object { $_.Current.Name -match '^(ЦП|CPU)' } | Select-Object -First 1
  if ($cpu) { try { $cpu.SetFocus(); Log "focus on first list item" } catch { Log ("SetFocus: " + $_.Exception.Message) } }
  Start-Sleep -Milliseconds 500
  [System.Windows.Forms.SendKeys]::SendWait($Keys); Log ("sent keys " + $Keys)
  Start-Sleep -Seconds 3
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size); $g.Dispose()
  $bmp.Save("C:\elish\gpu\$Out.png", [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  Log "saved $Out.png"
} catch { Log ("EXC: " + $_.Exception.Message) }
