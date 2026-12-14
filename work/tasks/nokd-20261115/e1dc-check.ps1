# e1dc-check.ps1 (2026-11-16) - ТОЛЬКО ЧТЕНИЕ: sha1 qcdxkm8250.sys в DriverStore и QCDX Start. Ожидание E1dc: p1r 4D24049F..., Start=4.
$d = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
'SYS_SHA1=' + (Get-FileHash -Algorithm SHA1 $d).Hash.ToUpper()
'QCDX_START=' + (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX').Start
