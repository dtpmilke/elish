param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1w.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1w.ps1 - заменить qcdxkm8250.sys в DriverStore на p1w (= p1v + правка p1t: смена корня по kgsl, 101 байт .text; work/dev/p1w).
# Гейт: текущий = подписанный p1v (3E7E8100). Бэкап текущего.
# QCDX Start=4 до замены и в конце (GPU запускает только arm под kd). Без перезагрузки.
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1w-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1W = "3E4720DB1033D1994E46D105FA410D3D973D037A"  # signed p1w (SIGNED.md 2026-11-17 12:01)
$SHA_P1V = "3E7E81009ACAC3734811AD84C747D5EFA4E4060E"  # allowed previous = p1v (signed 3E7E8100)
$PREV_OK = @($SHA_P1V)
function L($s){ Write-Output $s }

L "=== APPLY P1W $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_P1W -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_P1W is a placeholder"; exit 2 }
if ($PREV_OK -contains $SHA_P1W) { L "FATAL: SHA_P1W equals p1v"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1W) { L "FATAL: src sha1 mismatch (expected $SHA_P1W)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1W) {
  Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
  L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
  L "ALREADY P1W"; exit 0
}
if ($PREV_OK -notcontains $curHash) { L "FATAL: current .sys is not p1v ($curHash)"; exit 2 }
L "current = p1v"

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

$renamed = "qcdxkm8250.sys.pre-p1w-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1W) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

# Start=4 в конце (повторно и с проверкой)
Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1W OK ==="
