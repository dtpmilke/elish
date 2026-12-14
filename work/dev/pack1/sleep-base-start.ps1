$ErrorActionPreference = 'Continue'
$d = 'C:\elish\diag\sleep-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
New-Item -ItemType Directory -Force $d | Out-Null
Set-Content -Path 'C:\elish\diag\last-sleep-dir.txt' -Value $d -Encoding ASCII
'dir: ' + $d
'--- bcdedit current:'
cmd /c 'bcdedit /enum {current} 2>&1' | Select-String 'identifier|description|debug' | ForEach-Object { $_.Line }
cmd /c 'powercfg /a 2>&1' | Out-File "$d\powercfg-a.txt" -Encoding utf8
cmd /c 'powercfg /requests 2>&1' | Out-File "$d\requests-before.txt" -Encoding utf8
cmd /c 'powercfg /devicequery wake_armed 2>&1' | Out-File "$d\wake_armed.txt" -Encoding utf8
reg query 'HKLM\SYSTEM\CurrentControlSet\Control\Power' /v CsEnabled 2>&1 | Out-File "$d\reg-power.txt" -Encoding utf8
reg query 'HKLM\SYSTEM\CurrentControlSet\Control\Power' /v PlatformAoAcOverride 2>&1 | Out-File "$d\reg-power.txt" -Append -Encoding utf8
reg query 'HKLM\SYSTEM\CurrentControlSet\Services\qcpep\Parameters' /s 2>&1 | Out-File "$d\reg-qcpep.txt" -Encoding utf8
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst | Select-Object Sleep_* | Out-File "$d\sleepst-before.txt" -Encoding utf8
cmd /c 'logman query providers "{67627082-C357-4747-B8A1-93CC9718AA95}" 2>&1' | Out-File "$d\qcpep-provider.txt" -Encoding utf8
cmd /c "logman start qcpep-sleep -p {67627082-C357-4747-B8A1-93CC9718AA95} 0xffffffff 0xff -o $d\qcpep.etl -ets 2>&1"
'--- powercfg /a:'
Get-Content "$d\powercfg-a.txt" -Encoding UTF8 | Select-Object -First 25
