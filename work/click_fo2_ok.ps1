Add-Type -AssemblyName System.Windows.Forms
$ws = New-Object -ComObject WScript.Shell
$p = Get-Process FlatOut2 -EA SilentlyContinue
if ($p -and $p.MainWindowHandle -ne 0) {
  $ws.AppActivate($p.Id) | Out-Null
  Start-Sleep -Milliseconds 300
  [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
}
Start-Sleep -Seconds 3
$p2 = Get-Process FlatOut2 -EA SilentlyContinue
if ($p2) {
  $p2.PriorityClass = 'High'
  $p2.ProcessorAffinity = [IntPtr]240
}
