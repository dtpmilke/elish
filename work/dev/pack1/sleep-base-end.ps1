$ErrorActionPreference = 'Continue'
$d = (Get-Content 'C:\elish\diag\last-sleep-dir.txt').Trim()
cmd /c 'logman stop qcpep-sleep -ets 2>&1'
cmd /c 'powercfg /requests 2>&1' | Out-File "$d\requests-after.txt" -Encoding utf8
cmd /c "powercfg /sleepstudy /output $d\sleepstudy.html 2>&1"
cmd /c "powercfg /systempowerreport /output $d\systempower.html 2>&1"
cmd /c 'powercfg /lastwake 2>&1' | Out-File "$d\lastwake.txt" -Encoding utf8
Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,506,507; StartTime=(Get-Date).AddHours(-3)} -ErrorAction SilentlyContinue | Select-Object TimeCreated,Id,ProviderName,Message | Format-List | Out-File "$d\kernel-power.txt" -Encoding utf8
if (Test-Path C:\Windows\nvtbb.log) { Get-Content C:\Windows\nvtbb.log -Tail 200 | Out-File "$d\nvtbb-tail.txt" -Encoding utf8 }
cmd /c "tracerpt $d\qcpep.etl -of XML -o $d\qcpep.xml -y 2>&1" | Select-Object -Last 3
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
'Sleep_T=' + [DateTime]::FromFileTimeUtc([int64]$p.Sleep_T).ToLocalTime().ToString('T') + ' Valid=' + $p.Sleep_Valid + ' aosd=' + $p.Sleep_aosd_Count + ' cxsd=' + $p.Sleep_cxsd_Count + ' ddr=' + $p.Sleep_ddr_Count + ' apssValid=' + $p.Sleep_apss_Valid
'qcpep.xml size: ' + (Get-Item "$d\qcpep.xml" -ErrorAction SilentlyContinue).Length
'requests-after:'; Get-Content "$d\requests-after.txt" -Encoding UTF8 | Select-Object -First 30
'kernel-power:'; Get-Content "$d\kernel-power.txt" -Encoding UTF8 | Select-String 'TimeCreated|Id  ' | Select-Object -First 12
'nvtbb tail:'; Get-Content "$d\nvtbb-tail.txt" -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 12
