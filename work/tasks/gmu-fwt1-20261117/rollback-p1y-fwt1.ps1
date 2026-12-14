param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1x.sys"
)
$ErrorActionPreference = 'Stop'
# rollback-p1y-fwt1.ps1 - откат DriverStore с p1y-fwt1 обратно на подписанный p1x (work/dev/signed).
# Гейт: текущий = подписанный p1y-fwt1. Бэкап текущего.
# QCDX Start=4 до замены и в конце. Без перезагрузки.
# !!! SHA_P1Y — placeholder: заполнить sha1 подписанного p1y-fwt1 после sign-p1y-fwt1.sh !!!
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\rollback-p1y-fwt1-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1Y = "E6D9CDD2F7D80734D34A5A213F3636D38D368A72"
$SHA_P1X = "1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931"
function L($s){ Write-Output $s }

L "=== ROLLBACK P1Y-FWT1 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_P1Y -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_P1Y is a placeholder"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1X) { L "FATAL: src sha1 mismatch (expected p1x $SHA_P1X)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -ne $SHA_P1Y) { L "FATAL: current .sys is not p1y-fwt1"; exit 2 }

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
$bakSys = Join-Path $bakDir ("qcdxkm8250.prev." + $curHash.Substring(0,8) + ".sys")
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force

takeown.exe /f $dstDir /a | Out-Null
icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null

$renamed = "qcdxkm8250.sys.rollback-p1y-fwt1-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1X) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.Subject)

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== ROLLBACK OK ==="
