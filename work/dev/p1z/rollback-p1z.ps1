param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1y.sys"
)
$ErrorActionPreference = 'Stop'
# rollback-p1z.ps1 - ОТКАТ: вернуть проверенный драйвер (p1y, p1x или r9) вместо p1z.
# Гейт: текущий = подписанный p1z (0352412D).
# QCDX Start=4 до и после. Без перезагрузки.
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\rollback-p1z-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1Z = "0352412D26A1776DF4B10CB015860B98A1EA9A29"  # current must be signed p1z
$SHA_P1Y = "94FD2215E63CDB724183FFCB77F24C69C4469667"  # signed p1y
$SHA_R9  = "22A1410B97C2FB70F659A4B1CAF1EB24D6A53472"  # safe rollback baseline
$SHA_P1X = "1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931"  # p1x
$TARGETS = @($SHA_P1Y, $SHA_P1X, $SHA_R9)
function L($s){ Write-Output $s }

L "=== ROLLBACK FROM P1Z $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($TARGETS -notcontains $srcHash) { L "FATAL: src sha1 is not an approved rollback target ($srcHash)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $srcHash) {
  Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
  L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
  L "ALREADY TARGET DRIVER"; exit 0
}
if ($curHash -ne $SHA_P1Z) { L "FATAL: current .sys is not p1z ($curHash)"; exit 2 }

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
L ("QCDX Start (before) = " + (Get-ItemProperty -Path $svcPath).Start)

New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
$bakSys = Join-Path $bakDir ("qcdxkm8250.prev." + $curHash.Substring(0,8) + ".sys")
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
$bakHash = (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper()
L ("backup = " + $bakSys + " sha1=" + $bakHash)
if ($bakHash -ne $curHash) { L "FATAL: backup sha1 mismatch"; exit 2 }

takeown.exe /f $dstDir /a | Out-Null
icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null

$renamed = "qcdxkm8250.sys.pre-rollback-p1z-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $srcHash) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== ROLLBACK FROM P1Z OK ==="
