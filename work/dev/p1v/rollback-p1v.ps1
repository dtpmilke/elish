param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1r.sys"
)
$ErrorActionPreference = 'Stop'
# rollback-p1v.ps1 - ОТКАТ: вернуть подписанный p1r (4D24049F) вместо p1v. Гейт: текущий = подписанный p1v (SHA_PREV, вписывает координатор).
# Src = C:\elish\gpu\qcdxkm8250-s4a-p1r.sys (его клали e1db-apply.sh / e1dd-apply.sh через scp в /elish/gpu/; sha1 проверяется, при отсутствии - FATAL).
# QCDX Start=4 до замены и в конце (GPU запускает только gpu-arm.ps1 под kd). Без перезагрузки.
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\rollback-p1v-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_NEW = "4D24049F07FC12A9867DE5783A1910253A5B8967"  # target = p1r (signed 4D24049F)
$SHA_P1S = "EF1A0C54A52ECE4ACC9A70734DE267450CB08822"  # p1s (signed) - не должен совпасть с SHA_PREV
$SHA_PREV = "3E7E81009ACAC3734811AD84C747D5EFA4E4060E"  # COORDINATOR: upper-case sha1 (40 hex) of the SIGNED p1v (previous); until set the script exits FATAL
function L($s){ Write-Output $s }

L "=== ROLLBACK TO P1R $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_PREV -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_PREV is a placeholder - the coordinator must set the sha1 of the signed p1v first"; exit 2 }
if ($SHA_PREV -eq $SHA_NEW -or $SHA_PREV -eq $SHA_P1S) { L "FATAL: SHA_PREV equals p1r or p1s"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_NEW) { L "FATAL: src sha1 mismatch (expected $SHA_NEW)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_NEW) {
  Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
  L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
  L "ALREADY P1R"; exit 0
}
if ($curHash -ne $SHA_PREV) { L "FATAL: current .sys is not p1v ($curHash)"; exit 2 }

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
L ("QCDX Start (before) = " + (Get-ItemProperty -Path $svcPath).Start)

New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
$bakSys = Join-Path $bakDir ("qcdxkm8250.prev." + $curHash.Substring(0,8) + ".sys")
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
$bakHash = (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper()
L ("backup = " + $bakSys + " sha1=" + $bakHash)
if ($bakHash -ne $curHash) { L "FATAL: backup sha1 mismatch"; exit 2 }

# COMMANDS 4: grant BEFORE copy in DriverStore, unconditionally (no /r)
takeown.exe /f $dstDir /a | Out-Null
icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null

$renamed = "qcdxkm8250.sys.pre-rollback-p1v-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_NEW) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

# Start=4 в конце (повторно и с проверкой)
Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== ROLLBACK TO P1R OK ==="
