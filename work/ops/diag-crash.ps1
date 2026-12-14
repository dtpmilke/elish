$ErrorActionPreference = 'SilentlyContinue'
'=== EVENTS (25 min) ==='
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-25)} |
  Where-Object { $_.ProviderName -match 'BugCheck|Kernel-PnP|Kernel-Power|WER' -or $_.Message -match 'qcdx|QCDX' } |
  Select-Object -First 15
foreach ($e in $ev) {
  $m = ($e.Message -split "`r?`n")[0]
  if ($m.Length -gt 160) { $m = $m.Substring(0,160) }
  '{0:HH:mm:ss} | {1} | {2} | {3}' -f $e.TimeCreated, $e.ProviderName, $e.Id, $m
}

'=== CODE INTEGRITY (20 min) ==='
$ci = Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-CodeIntegrity/Operational'; StartTime=(Get-Date).AddMinutes(-20)} |
  Select-Object -First 6
foreach ($e in $ci) {
  $m = ($e.Message -split "`r?`n")[0]
  if ($m.Length -gt 150) { $m = $m.Substring(0,150) }
  '{0:HH:mm:ss} | {1} | {2}' -f $e.TimeCreated, $e.Id, $m
}

'=== DUMPFILES ==='
Get-ChildItem 'C:\Windows\LiveKernelReports' -Recurse -File -EA SilentlyContinue | Sort-Object LastWriteTime -Desc | Select-Object -First 5 FullName, Length, LastWriteTime | Format-Table -AutoSize
Get-ChildItem 'C:\Windows\Minidump' -File -EA SilentlyContinue | Sort-Object LastWriteTime -Desc | Select-Object -First 5 Name, Length, LastWriteTime | Format-Table -AutoSize

'=== SERVICE STATE ==='
sc.exe query QCDX
'SIG=' + (Get-AuthenticodeSignature 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys').Status
'done'
