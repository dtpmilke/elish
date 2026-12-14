param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-s4a-p1c.sys"
)
$ErrorActionPreference = 'Stop'
# apply-p1c.ps1 - replace qcdxkm8250.sys in DriverStore with p1c. Based on work\ops\apply-e4s.ps1 (proven 2026-11-09).
# Differences: expects current = E4s, keeps QCDX Start=4 at the end (GPU is started only by gpu-arm.ps1 under kd).
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1c-" + (Get-Date -Format 'yyyyMMddHHmmss')
$SHA_P1C = "52AD1A141E7B3409F662D7148B90B241E48D2328"
$SHA_E4S = "76992844EF77C48EEE13DD7527C97AF14049B11E"
function L($s){ Write-Output $s }

L "=== APPLY P1C $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_P1C) { L "FATAL: src sha1 mismatch (expected $SHA_P1C)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_P1C) { L "ALREADY P1C"; exit 0 }
if ($curHash -ne $SHA_E4S) { L "FATAL: current .sys is not E4s ($curHash)"; exit 2 }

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

$renamed = "qcdxkm8250.sys.pre-p1c-" + (Get-Date -Format 'yyyyMMddHHmmss')
Rename-Item -LiteralPath $dstSys -NewName $renamed
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1C) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$b = [System.IO.File]::ReadAllBytes($dstSys)
L ("slot@0x19bd80 = " + (($b[0x19bd80..(0x19bd80+7)] | ForEach-Object { $_.ToString('x2') }) -join ' '))
L ("mask@0x2256c8 = " + (($b[0x2256C8..(0x2256C8+3)] | ForEach-Object { $_.ToString('x2') }) -join ' '))

$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)
try { Write-VolumeCache -DriveLetter C | Out-Null; L "flush ok" } catch { L ("flush warn: " + $_.Exception.Message) }
L "=== APPLY P1C OK ==="
