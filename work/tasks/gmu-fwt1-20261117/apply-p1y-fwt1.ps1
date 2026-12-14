param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1y-fwt1.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1y-fwt1.ps1 - заменить qcdxkm8250.sys в DriverStore на p1y-fwt1 (= p1x + FWT1-счётчик HFI IRQ; work/tasks/gmu-fwt1-20261117).
# Гейт: текущий = подписанный p1x (1E2BEA09). Бэкап текущего.
# QCDX Start=4 до замены и в конце. Без перезагрузки.
# !!! SHA_P1Y — placeholder: заполнить sha1 подписанного p1y-fwt1 после sign-p1y-fwt1.sh !!!
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1y-fwt1-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1Y = "E6D9CDD2F7D80734D34A5A213F3636D38D368A72"
$SHA_P1X = "1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931"  # allowed previous = p1x
$PREV_OK = @($SHA_P1X)
function L($s){ Write-Output $s }

L "=== APPLY P1Y-FWT1 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if ($SHA_P1Y -notmatch '^[0-9A-F]{40}$') { L "FATAL: SHA_P1Y is a placeholder"; exit 2 }
if ($PREV_OK -contains $SHA_P1Y) { L "FATAL: SHA_P1Y equals p1x"; exit 2 }
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1Y) { L "FATAL: src sha1 mismatch (expected $SHA_P1Y)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1Y) {
  Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
  L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
  L "ALREADY P1Y"; exit 0
}
if ($PREV_OK -notcontains $curHash) { L "FATAL: current .sys is not p1x ($curHash)"; exit 2 }
L "current = p1x"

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

$renamed = "qcdxkm8250.sys.pre-p1y-fwt1-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1Y) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.Subject)

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
$start = (Get-ItemProperty -Path $svcPath).Start
L ("QCDX Start (final) = " + $start)
if ($start -ne 4) { L "FATAL: QCDX Start is not 4"; exit 2 }
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1Y-FWT1 OK ==="
