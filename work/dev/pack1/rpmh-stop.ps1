$ErrorActionPreference = 'Continue'
$d = (Get-Content 'C:\elish\diag\last-sleep-dir.txt').Trim()
cmd /c 'logman stop qcpep-rpmh -ets 2>&1'
Start-Sleep 2
Get-ChildItem C:\PerfLogs\Admin -Recurse -ErrorAction SilentlyContinue | Select-Object FullName,Length,LastWriteTime | Format-Table -AutoSize | Out-String
$etl = Get-ChildItem C:\PerfLogs\Admin -Recurse -Filter '*.etl' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
if ($etl) {
  Copy-Item $etl.FullName "$d\qcpep-rpmh.etl" -Force
  cmd /c "tracerpt $d\qcpep-rpmh.etl -of CSV -o $d\qcpep-rpmh.csv -y 2>&1" | Select-Object -Last 3
  $n = (Get-Content "$d\qcpep-rpmh.csv" -ErrorAction SilentlyContinue | Measure-Object -Line).Lines
  "csv lines: $n"
  Get-Content "$d\qcpep-rpmh.csv" -ErrorAction SilentlyContinue | Select-Object -First 25 | ForEach-Object { $_.Substring(0, [Math]::Min(230, $_.Length)) }
} else { 'нет .etl' }
