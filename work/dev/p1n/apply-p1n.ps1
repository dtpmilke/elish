param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1n.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1n.ps1 - replace qcdxkm8250.sys in DriverStore with p1n (= p1m + A6x SleepMode default 3->0, IFPC off). Gate: current = p1m.
# Differences: expects current = p1m, keeps QCDX Start=4 at the end (GPU is started only by gpu-arm.ps1 under kd).
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1n-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1N = "C5F3778589B44F5040FEC13D38AD5843EEB7CED5"
$SHA_PREV = "A6F4CBF7A5FE649729A44826BCB384DF0E87B202"  # previous = p1m (signed a6f4cbf7)
function L($s){ Write-Output $s }

L "=== APPLY P1N $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1N) { L "FATAL: src sha1 mismatch (expected $SHA_P1N)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1N) { L "ALREADY P1N"; exit 0 }
if ($curHash -ne $SHA_PREV) { L "FATAL: current .sys is not p1m ($curHash)"; exit 2 }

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

$renamed = "qcdxkm8250.sys.pre-p1n-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1N) { L "FATAL: new .sys sha1 mismatch"; exit 2 }


$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1N OK ==="
