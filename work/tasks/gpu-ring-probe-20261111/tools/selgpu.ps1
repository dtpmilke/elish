# selgpu.ps1 - в Диспетчере задач (вкладка «Производительность») выбирает пункт GPU через UI Automation и снимает экран -> C:\elish\gpu\screen-gpu.png ; лог C:\elish\gpu\selgpu.log
$logf = 'C:\elish\gpu\selgpu.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
try {
  Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
  $tm = Get-Process Taskmgr -ErrorAction Stop | Select-Object -First 1
  $root = [System.Windows.Automation.AutomationElement]::RootElement
  $win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $tm.Id)))
  if (-not $win) { Log "окно Taskmgr не найдено (pid=$($tm.Id))"; return }
  Log ("window: '" + $win.Current.Name + "'")
  $all = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
  Log ("descendants: " + $all.Count)
  $hits = @()
  foreach ($e in $all) { $n = $e.Current.Name; if ($n -match 'GPU|Qualcomm|Adreno') { $hits += $e; Log ("  hit: '" + ($n -replace "`r|`n", ' ') + "' type=" + $e.Current.ControlType.ProgrammaticName + " offscreen=" + $e.Current.IsOffscreen) } }
  $target = $hits | Where-Object { $_.Current.Name -match '^GPU' } | Select-Object -First 1
  if (-not $target) { $target = $hits | Select-Object -First 1 }
  if ($target) {
    try { $sp = $target.GetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern); $sp.ScrollIntoView(); Log "ScrollIntoView ok" } catch { Log ("ScrollIntoView: " + $_.Exception.Message) }
    Start-Sleep -Milliseconds 500
    try { $sel = $target.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern); $sel.Select(); Log "Select ok" } catch { Log ("Select: " + $_.Exception.Message); try { $inv = $target.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern); $inv.Invoke(); Log "Invoke ok" } catch { Log ("Invoke: " + $_.Exception.Message) } }
    Start-Sleep -Seconds 3
  } else { Log "элемент GPU не найден" }
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size); $g.Dispose()
  $bmp.Save('C:\elish\gpu\screen-gpu.png', [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  Log "saved screen-gpu.png"
} catch { Log ("EXC: " + $_.Exception.Message) }
