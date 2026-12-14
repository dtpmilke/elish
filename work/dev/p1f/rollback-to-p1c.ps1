$ErrorActionPreference='Stop'
$dst='C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$bak=(Get-ChildItem 'C:\elish\gpu\backup\p1d-20261112210331\qcdxkm8250.prev.52AD1A14.sys').FullName
$P1C='52AD1A141E7B3409F662D7148B90B241E48D2328'
if ((Get-FileHash -Algorithm SHA1 $bak).Hash -ne $P1C) { 'FATAL bak hash'; exit 2 }
$cur=(Get-FileHash -Algorithm SHA1 $dst).Hash; "cur=$cur"
if ($cur -eq $P1C) { 'ALREADY P1C'; exit 0 }
Rename-Item -LiteralPath $dst -NewName ('qcdxkm8250.sys.pre-rollback-'+(Get-Date -Format 'yyyyMMddHHmmss'))
Copy-Item -LiteralPath $bak -Destination $dst -Force
$n=(Get-FileHash -Algorithm SHA1 $dst).Hash; "new=$n"
if ($n -ne $P1C) { 'FATAL new hash'; exit 2 }
"SIG=" + (Get-AuthenticodeSignature $dst).Status
"QCDX Start=" + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
Write-VolumeCache -DriveLetter C
'ROLLBACK OK'
