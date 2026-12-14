param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1q.sys"
)
$ErrorActionPreference = 'Stop'
# rollback-p1r.ps1 - ОТКАТ: вернуть p1q (D2C3F8BA) вместо p1r. Gate: current = p1r (signed sha1 - SHA_PREV, задаёт координатор). Src = C:\elish\gpu\qcdxkm8250-s4a-p1q.sys (его кладёт e1da-apply.sh).
# Differences: expects current = p1r, keeps QCDX Start=4 at the end (GPU is started only by gpu-arm.ps1 under kd).
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\rollback-p1r-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_NEW = "D2C3F8BAA29AE45451EEFEA464A47114C3C83A91"  # target = p1q (signed D2C3F8BA)
$SHA_PREV = "4D24049F07FC12A9867DE5783A1910253A5B8967"  # COORDINATOR: upper-case sha1 (40 hex) of the SIGNED p1r (previous); until set the script exits FATAL
function L($s){ Write-Output $s }

L "=== ROLLBACK TO P1Q $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_PREV -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_PREV is a placeholder - the coordinator must set the sha1 of the signed p1r first"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_NEW) { L "FATAL: src sha1 mismatch (expected $SHA_NEW)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_NEW) { L "ALREADY P1Q"; exit 0 }
if ($curHash -ne $SHA_PREV) { L "FATAL: current .sys is not p1r ($curHash)"; exit 2 }

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord

New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
$bakSys = Join-Path $bakDir ("qcdxkm8250.prev." + $curHash.Substring(0,8) + ".sys")
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
$bakHash = (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper()
L ("backup = " + $bakSys + " sha1=" + $bakHash)
if ($bakHash -ne $SHA_PREV) { L "FATAL: backup sha1 mismatch"; exit 2 }

# COMMANDS 4: grant BEFORE copy in DriverStore, unconditionally (no /r)
takeown.exe /f $dstDir /a | Out-Null
icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null

$renamed = "qcdxkm8250.sys.pre-rollback-p1r-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_NEW) { L "FATAL: new .sys sha1 mismatch"; exit 2 }


$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== ROLLBACK TO P1Q OK ==="
