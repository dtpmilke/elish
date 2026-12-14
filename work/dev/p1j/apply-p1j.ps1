param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1j.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1j.ps1 - replace qcdxkm8250.sys in DriverStore with p1j. Based on work\ops\apply-e4s.ps1 (proven 2026-11-09).
# Differences: expects current = p1i, keeps QCDX Start=4 at the end (GPU is started only by gpu-arm.ps1 under kd).
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1j-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1J = "09D602506097056496023379994B94AC08371B60"
$SHA_E4S = "6EE727203F1EFE8872E559F6D1705C3156FC0A4B"  # previous = p1i
function L($s){ Write-Output $s }

L "=== APPLY P1J $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1J) { L "FATAL: src sha1 mismatch (expected $SHA_P1J)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1J) { L "ALREADY P1J"; exit 0 }
if ($curHash -ne $SHA_E4S) { L "FATAL: current .sys is not p1i ($curHash)"; exit 2 }

Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord

New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
$bakSys = Join-Path $bakDir ("qcdxkm8250.prev." + $curHash.Substring(0,8) + ".sys")
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
$bakHash = (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper()
L ("backup = " + $bakSys + " sha1=" + $bakHash)
if ($bakHash -ne $SHA_E4S) { L "FATAL: backup sha1 mismatch"; exit 2 }

# COMMANDS 4: grant BEFORE copy in DriverStore, unconditionally (no /r)
takeown.exe /f $dstDir /a | Out-Null
icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null

$renamed = "qcdxkm8250.sys.pre-p1j-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1J) { L "FATAL: new .sys sha1 mismatch"; exit 2 }


$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1J OK ==="
