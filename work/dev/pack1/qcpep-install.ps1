$ErrorActionPreference = 'Stop'
$new = 'C:\elish\pkg\qcpep8250-lpi.sys'; $want = '319e01e9a9c5899ce95fcac9420e51857ca435ae'
$dir = 'C:\Windows\System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89'
$dst = "$dir\qcpep8250.sys"
if ((Get-FileHash $new -Algorithm SHA1).Hash.ToLower() -ne $want) { throw 'new sha1' }
if ((Get-AuthenticodeSignature $new).Status -eq 'NotSigned') { throw 'not signed' }
$cur = (Get-FileHash $dst -Algorithm SHA1).Hash.ToLower(); "текущий qcpep: $cur"
if ($cur.Substring(0,8) -ne '1216d3ca') { throw "неожиданный текущий qcpep $cur" }
$bk = 'C:\elish\pkg\backup-qcpep-lpi'; New-Item -ItemType Directory -Force $bk | Out-Null
Copy-Item $dst "$bk\qcpep8250.$($cur.Substring(0,8)).sys" -Force
if ((Get-FileHash "$bk\qcpep8250.$($cur.Substring(0,8)).sys" -Algorithm SHA1).Hash.ToLower() -ne $cur) { throw 'backup copy mismatch' }
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
try { Rename-Item -LiteralPath $dst -NewName "qcpep8250.sys.pre-lpi-$ts" -ErrorAction Stop }
catch { "rename отказан ($_), права на папку"; & takeown.exe /f $dir /a | Out-Null; & icacls.exe $dir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null; Rename-Item -LiteralPath $dst -NewName "qcpep8250.sys.pre-lpi-$ts" -ErrorAction Stop }
Copy-Item $new $dst -Force
$h = (Get-FileHash $dst -Algorithm SHA1).Hash.ToLower(); if ($h -ne $want) { throw "после копии $h" }
"ok qcpep = $h (старый: qcpep8250.sys.pre-lpi-$ts и $bk)"
$q = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters; "params: LPIPEP=$($q.EnableACPILPIPEP) SysLPM_dis=$($q.DisableSystemLPM) EPM=$($q.EnableProcessorManagement)"
Write-VolumeCache -DriveLetter C
