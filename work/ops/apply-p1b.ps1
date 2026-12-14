param(
  [string]$P1bSrc = "C:\elish\gpu\qcdxkm8250-s4a-p1b.sys"
)
$ErrorActionPreference = 'Stop'

$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
$dstDir  = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys  = Join-Path $dstDir "qcdxkm8250.sys"
$bakDir  = "C:\elish\gpu\backup\p1b-20261108"
$bakSys  = Join-Path $bakDir "qcdxkm8250.460a6adb.sys"

$SHA_ORIG = "460A6ADB796E9CB3CC41595AF2AA985FE90E14F0"
$SHA_P1B  = "45531E8841DCCE0FA593C2FA3AD43263076A2CAA"

function L($s){ Write-Output $s }

L "=== APPLY P1b $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

# --- 0. verify P1b source present + sha1 ---
if (-not (Test-Path $P1bSrc)) { L "FATAL: P1b source not found: $P1bSrc"; exit 2 }
$p1bHash = (Get-FileHash -Algorithm SHA1 $P1bSrc).Hash.ToUpper()
L ("P1b src sha1 = " + $p1bHash)
if ($p1bHash -ne $SHA_P1B) { L "FATAL: P1b sha1 mismatch (expected $SHA_P1B)"; exit 2 }
$sig = Get-AuthenticodeSignature $P1bSrc
L ("P1b Authenticode = " + $sig.Status)

# --- 1. confirm current state ---
$q = Get-ItemProperty -Path $svcPath -ErrorAction SilentlyContinue
L ("QCDX Start before = " + $q.Start)
if ($q.Start -ne 4) { L "FATAL: expected Start=4, got " + $q.Start; exit 2 }

$curHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("current .sys sha1 = " + $curHash)
if ($curHash -ne $SHA_ORIG) { L "FATAL: current .sys is not s4a ($curHash)"; exit 2 }

# --- 2. set QCDX Start=3 ---
Set-ItemProperty -Path $svcPath -Name "Start" -Value 3 -Type DWord
$q2 = Get-ItemProperty -Path $svcPath
L ("QCDX Start after = " + $q2.Start)
if ($q2.Start -ne 3) { L "FATAL: failed to set Start=3"; exit 2 }

# --- 3. backup current .sys ---
New-Item -ItemType Directory -Path $bakDir -Force | Out-Null
Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
$bakHash = (Get-FileHash -Algorithm SHA1 $bakSys).Hash.ToUpper()
L ("backup sha1 = " + $bakHash)
if ($bakHash -ne $SHA_ORIG) { L "FATAL: backup sha1 mismatch"; exit 2 }

# --- 4. rename current .sys (take ownership if needed) ---
$renamedLeaf = "qcdxkm8250.sys.pre-p1b-" + (Get-Date -Format 'yyyyMMddHHmmss')
try {
  Rename-Item -LiteralPath $dstSys -NewName $renamedLeaf -ErrorAction Stop
} catch {
  L ("rename failed, taking ownership: " + $_.Exception.Message)
  takeown.exe /f $dstDir /r /d y | Out-Null
  icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null
  Rename-Item -LiteralPath $dstSys -NewName $renamedLeaf -ErrorAction Stop
}
L ("renamed old .sys -> " + $renamedLeaf)

# --- 5. copy P1b in place ---
Copy-Item -LiteralPath $P1bSrc -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1B) { L "FATAL: new .sys sha1 mismatch"; exit 2 }

# --- 6. flush volume cache ---
try { Write-VolumeCache -DriveLetter C | Out-Null } catch { L ("flush warn: " + $_.Exception.Message) }

L "=== APPLY OK ==="
