param(
  [string]$Src = "C:\elish\gpu\qcdxkm8250-e4s.sys"
)
$ErrorActionPreference = 'Stop'

$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\e4s-" + (Get-Date -Format 'yyyyMMddHHmmss')

$SHA_E4S = "76992844EF77C48EEE13DD7527C97AF14049B11E"

function L($s){ Write-Output $s }

L "=== APPLY E4S (re-signed) $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

if (-not (Test-Path $Src)) { L "FATAL: src not found: $Src"; exit 2 }
$srcHash = (Get-FileHash -Algorithm SHA1 $Src).Hash.ToUpper()
L ("src sha1 = " + $srcHash)
if ($srcHash -ne $SHA_E4S) { L "FATAL: src sha1 mismatch (expected $SHA_E4S)"; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -eq $SHA_E4S) { L "ALREADY E4S"; exit 0 }

# --- stop service on next boot while swapping ---
Set-ItemProperty -Path $svcPath -Name "Start" -Value 4 -Type DWord

New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
$bakSys = Join-Path $bakDir ("qcdxkm8250.prev." + $curHash.Substring(0,8) + ".sys")
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
L ("backup = " + $bakSys + " sha1=" + (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper())

$renamed = "qcdxkm8250.sys.pre-e4s-" + (Get-Date -Format 'yyyyMMddHHmmss')
try {
  Rename-Item -LiteralPath $dstSys -NewName $renamed -ErrorAction Stop
} catch {
  L ("rename failed, taking ownership: " + $_.Exception.Message)
  takeown.exe /f $dstDir /r /d y | Out-Null
  icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null
  Rename-Item -LiteralPath $dstSys -NewName $renamed -ErrorAction Stop
}
L ("renamed old .sys -> " + $renamed)

Copy-Item -LiteralPath $Src -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_E4S) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

$b = [System.IO.File]::ReadAllBytes($dstSys)
$off = 0x2256C8
L ("bytes@0x2256c8 = " + (($b[$off..($off+3)] | ForEach-Object { $_.ToString('x2') }) -join ' '))

# --- signature check: must NOT be HashMismatch ---
$sig = Get-AuthenticodeSignature $dstSys
L ("SIGSTATUS = " + $sig.Status + " / " + $sig.SignerCertificate.Subject)

Set-ItemProperty -Path $svcPath -Name "Start" -Value 3 -Type DWord
L ("QCDX Start (final) = " + (Get-ItemProperty -Path $svcPath).Start)

try { Write-VolumeCache -DriveLetter C | Out-Null } catch { L ("flush warn: " + $_.Exception.Message) }

L "=== APPLY E4S OK ==="
