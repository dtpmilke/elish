$d = (Get-Content 'C:\elish\diag\last-sleep-dir.txt').Trim()
'--- qcpep.xml:'
Get-Content "$d\qcpep.xml" -Encoding UTF8 -Raw | ForEach-Object { $_.Substring(0, [Math]::Min(3300, $_.Length)) }
'--- qcpep-provider:'
Get-Content "$d\qcpep-provider.txt" -Encoding UTF8 | Select-Object -First 12
'--- sleepstudy.html: ключевые числа'
$h = Get-Content "$d\sleepstudy.html" -Raw -Encoding UTF8
foreach ($k in 'LowPowerStateTime','DripsTransitions','IsDebuggerEnabled','ExternalMonitorConnected','MonitorPowerOnTime','TotalDripsTime','HwDripsTime','InStandbyTime') {
  $m = [regex]::Matches($h, "\b$k\b[^0-9A-Za-z]{1,6}([0-9A-Za-z.]+)") | Select-Object -First 3
  "{0}: {1}" -f $k, (($m | ForEach-Object { $_.Groups[1].Value }) -join ',')
}
([regex]::Matches($h, 'Sleep Study Phase[^<]{0,80}|Low Power Phase[^<]{0,60}|Resiliency[^<]{0,60}') | Select-Object -First 6 | ForEach-Object { $_.Value }) -join ' || '
