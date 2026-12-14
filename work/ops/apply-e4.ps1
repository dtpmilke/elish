param(
  [string]$E4Src = "C:\elish\gpu\qcdxkm8250-s4a-p1b2.sys"
)
$ErrorActionPreference = 'Stop'

$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\e4-" + (Get-Date -Format 'yyyyMMddHHmmss')
$bakSys  = Join-Path $bakDir "qcdxkm8250.s4a-p1b.45531e88.sys"

$SHA_P1B = "45531E8841DCCE0FA593C2FA3AD43263076A2CAA"
$SHA_E4  = "A7D0384845951E4AF46AED628B834472451E0CBA"

function L($s){ Write-Output $s }

L "=== APPLY E4 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

if (-not (Test-Path $E4Src)) { L "FATAL: E4 source not found: $E4Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $E4Src).Hash.ToUpper()
L ("E4 src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_E4) { L "FATAL: E4 sha1 mismatch (expected $SHA_E4)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_E4) { L "ALREADY E4 - nothing to do"; exit 0 }
if ($curHash -ne $SHA_P1B) { L "FATAL: current .sys is not P1b ($curHash)"; exit 2 }

# --- stop service from starting on next boot while we swap the binary ---
Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord
L ("QCDX Start (temp) = " + (Get-ItemProperty -Path $svcPath).Start)

New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
$bakHash = (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper()
L ("backup = " + $bakSys + " sha1=" + $bakHash)
if ($bakHash -ne $SHA_P1B) { L "FATAL: backup sha1 mismatch"; exit 2 }

$renamedLeaf = "qcdxkm8250.sys.pre-e4-" + (Get-Date -Format 'yyyyMMddHHmmss')
try {
  Rename-Item -LiteralPath $dstSys -NewName $renamedLeaf -ErrorAction Stop
} catch {
  L ("rename failed, taking ownership: " + $_.Exception.Message)
  takeown.exe /f $dstDir /r /d y | Out-Null
  icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null
  Rename-Item -LiteralPath $dstSys -NewName $renamedLeaf -ErrorAction Stop
}
L ("renamed old .sys -> " + $renamedLeaf)

Copy-Item -LiteralPath $E4Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_E4) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$b = [System.IO.File]::ReadAllBytes($dstSys)
$off = 0x2256C8
$tail = ($b[$off..($off+3)] | ForEach-Object { $_.ToString('x2') }) -join ' '
L ("bytes@0x2256c8 = " + $tail)

Set-ItemProperty -Path $svcPath -Name "Start" -Value 3 -Type DWord
L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)

try { Write-VolumeCache -DriveLetter C | Out-Null } catch { L ("flush warn: " + $_.Exception.Message) }

L "=== APPLY E4 OK ==="
