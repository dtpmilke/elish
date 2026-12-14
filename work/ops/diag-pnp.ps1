$ErrorActionPreference = 'SilentlyContinue'
'=== KERNEL-PNP (40 min) ==='
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-PnP'; StartTime=(Get-Date).AddMinutes(-40)} |
  Select-Object -First 15 | ForEach-Object {
    $m = ($_.Message -split "`r?`n")[0]; if ($m.Length -gt 200) { $m = $m.Substring(0,200) }
    '{0:HH:mm:ss} | {1} | {2}' -f $_.TimeCreated, $_.Id, $m
  }

'=== WER REPORTS (qcdx) ==='
Get-ChildItem 'C:\ProgramData\Microsoft\Windows\WER\ReportArchive','C:\ProgramData\Microsoft\Windows\WER\ReportQueue' -Directory -EA SilentlyContinue |
  Where-Object { $_.Name -match 'qcdx|QCDX' } | Sort-Object LastWriteTime -Desc | Select-Object -First 5 |
  ForEach-Object {
    $rep = Join-Path $_.FullName 'Report.wer'
    $txt = if (Test-Path $rep) { Get-Content $rep -TotalCount 60 } else { @() }
    $lines = $txt | Where-Object { $_ -match '^(EventType|AppName|Sig\[|EventName|Response\.Type|ProblemSignatures|DynamicSig)' } | Select-Object -First 12
    '--- ' + $_.Name + ' ---'
    $lines
  }

'=== SETUPAPI TAIL (qcdx) ==='
$log = 'C:\Windows\INF\setupapi.dev.log'
if (Test-Path $log) {
  $hits = Select-String -Path $log -Pattern 'qcdx' -SimpleMatch -EA SilentlyContinue | Select-Object -Last 8
  foreach ($h in $hits) { $h.Line.Trim() }
}
'done'
