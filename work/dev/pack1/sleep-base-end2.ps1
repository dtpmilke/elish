$ErrorActionPreference = 'Continue'
$d = (Get-Content 'C:\elish\diag\last-sleep-dir.txt').Trim()
cmd /c 'logman stop qcpep-sleep2 -ets 2>&1'
cmd /c "powercfg /sleepstudy /output $d\sleepstudy.html 2>&1"
cmd /c "tracerpt $d\qcpep.etl -of CSV -o $d\qcpep.csv -y 2>&1" | Select-Object -Last 2
'csv lines: ' + (Get-Content "$d\qcpep.csv" -ErrorAction SilentlyContinue | Measure-Object -Line).Lines
Get-Content "$d\qcpep.csv" -ErrorAction SilentlyContinue | Select-Object -First 40 | ForEach-Object { $_.Substring(0, [Math]::Min(240, $_.Length)) }
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
'Sleep_T=' + [DateTime]::FromFileTimeUtc([int64]$p.Sleep_T).ToLocalTime().ToString('T') + ' aosd=' + $p.Sleep_aosd_Count + ' cxsd=' + $p.Sleep_cxsd_Count + ' ddr=' + $p.Sleep_ddr_Count + ' apssValid=' + $p.Sleep_apss_Valid
Get-WinEvent -FilterHashtable @{LogName='System'; Id=506,507; StartTime=(Get-Date).AddHours(-1)} -ErrorAction SilentlyContinue | Select-Object TimeCreated,Id | Format-Table -AutoSize | Out-String
