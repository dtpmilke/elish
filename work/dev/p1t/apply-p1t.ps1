param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1t.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1t.ps1 - заменить qcdxkm8250.sys в DriverStore на p1t (= p1r + смена корня по образцу kgsl: WFM | SMMU_TABLE_UPDATE | WFM WFI |
#   SET_DRAW_STATE disable-all | EVENT 0x31 | [REG_TO_MEM]; без 0xbb08; эмиттер 0x1dfb8..0x1e01c, резерв 0x1c6fc/0x1c704 +6, D бюджета 0x1dfa4/0x1dfa8 +6).
# Гейт: текущий = подписанный p1s (EF1A0C54, стоит после E1dd) ИЛИ подписанный p1r (4D24049F). Бэкап текущего.
# QCDX Start=4 до замены и в конце (GPU запускает только gpu-arm.ps1 под kd). Без перезагрузки.
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1t-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1T = "FILL_AFTER_SIGNING"  # COORDINATOR: upper-case sha1 (40 hex) of the SIGNED p1t; until set the script exits FATAL
$SHA_P1S = "EF1A0C54A52ECE4ACC9A70734DE267450CB08822"  # allowed previous = p1s (signed EF1A0C54)
$SHA_P1R = "4D24049F07FC12A9867DE5783A1910253A5B8967"  # allowed previous = p1r (signed 4D24049F)
$PREV_OK = @($SHA_P1S, $SHA_P1R)
function L($s){ Write-Output $s }

L "=== APPLY P1T $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_P1T -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_P1T is a placeholder - the coordinator must set the sha1 of the signed p1t first"; exit 2 }
if ($PREV_OK -contains $SHA_P1T) { L "FATAL: SHA_P1T equals p1s or p1r"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1T) { L "FATAL: src sha1 mismatch (expected $SHA_P1T)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1T) {
  Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
  L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
  L "ALREADY P1T"; exit 0
}
if ($PREV_OK -notcontains $curHash) { L "FATAL: current .sys is neither p1s nor p1r ($curHash)"; exit 2 }
if ($curHash -eq $SHA_P1S) { L "current = p1s" } else { L "current = p1r" }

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

$renamed = "qcdxkm8250.sys.pre-p1t-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1T) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

# Start=4 в конце (повторно и с проверкой)
Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1T OK ==="
