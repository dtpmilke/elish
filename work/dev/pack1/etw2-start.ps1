$ErrorActionPreference = 'Continue'
$d = (Get-Content 'C:\elish\diag\last-sleep-dir.txt').Trim()
$d2 = $d + '-r2'; New-Item -ItemType Directory -Force $d2 | Out-Null
Set-Content -Path 'C:\elish\diag\last-sleep-dir.txt' -Value $d2 -Encoding ASCII
cmd /c "logman start qcpep-sleep2 -p {2C89C855-6301-41F9-BF56-63416DFE9CA9} 0xffffffff 0xff -o $d2\qcpep.etl -ets 2>&1"
cmd /c 'powercfg /requests 2>&1' | Out-File "$d2\requests-before.txt" -Encoding utf8
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst | Select-Object Sleep_* | Out-File "$d2\sleepst-before.txt" -Encoding utf8
'dir: ' + $d2
