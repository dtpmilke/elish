param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1s.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1s.ps1 - заменить qcdxkm8250.sys в DriverStore на p1s (= p1r + HLSQ_INVALIDATE_CMD 0xbb08=0x0007ffff + CP_WAIT_FOR_IDLE ПЕРЕД CP_SMMU_TABLE_UPDATE на смене корня:
#   начало эмиттера 0x1dfb8..0x1e010 переписано, хвост p1r 0x1e014..0x1e080 не тронут, резерв кольца 0x1c6fc/0x1c704 +3). Гейт: текущий = подписанный p1r (4D24049F).
# QCDX Start=4 в конце (GPU запускает только gpu-arm.ps1 под kd). Без перезагрузки.
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1s-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1S = "EF1A0C54A52ECE4ACC9A70734DE267450CB08822"  # COORDINATOR: upper-case sha1 (40 hex) of the SIGNED p1s; until set the script exits FATAL
$SHA_PREV = "4D24049F07FC12A9867DE5783A1910253A5B8967"  # previous = p1r (signed 4D24049F)
function L($s){ Write-Output $s }

L "=== APPLY P1S $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_P1S -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_P1S is a placeholder - the coordinator must set the sha1 of the signed p1s first"; exit 2 }
if ($SHA_P1S -eq $SHA_PREV) { L "FATAL: SHA_P1S equals SHA_PREV (p1r)"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1S) { L "FATAL: src sha1 mismatch (expected $SHA_P1S)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1S) {
  Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
  L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
  L "ALREADY P1S"; exit 0
}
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

$renamed = "qcdxkm8250.sys.pre-p1s-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1S) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

# Start=4 в конце (повторно и с проверкой)
Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1S OK ==="
