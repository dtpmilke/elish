$ErrorActionPreference = 'Stop'
$dstDir = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$dstSys = Join-Path $dstDir "qcdxkm8250.sys"
$P1bSrc = "C:\Users\user\qcdxkm8250-s4a-p1b.sys"
$SHA_P1B = "45531E8841DCCE0FA593C2FA3AD43263076A2CAA"
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"

function L($s){ Write-Output $s }

L "=== FIX-COPY $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

L "--- state before ---"
Get-ChildItem $dstDir -Filter "qcdxkm8250*" | ForEach-Object { L ("  " + $_.Name + "  " + $_.Length) }
L ("QCDX Start = " + (Get-ItemProperty -Path $svcPath).Start)

if (Test-Path $dstSys) {
  L "ERROR: qcdxkm8250.sys already exists - aborting to avoid clobbering."
  exit 2
}

L "--- takeown /a (ownership -> Administrators) ---"
& takeown.exe /f $dstDir /a 2>&1 | Select-Object -Last 2

L "--- icacls grant full -> Administrators ---"
& icacls.exe $dstDir /grant '*S-1-5-32-544:(OI)(CI)F' 2>&1 | Select-Object -Last 2

L "--- copy P1b in place ---"
Copy-Item -LiteralPath $P1bSrc -Destination $dstSys -Force
$newHash = (Get-FileHash -Algorithm SHA1 $dstSys).Hash.ToUpper()
L ("new .sys sha1 = " + $newHash)
if ($newHash -ne $SHA_P1B) { L "FATAL: sha1 mismatch (expected $SHA_P1B)"; exit 2 }

L "--- state after ---"
Get-ChildItem $dstDir -Filter "qcdxkm8250*" | ForEach-Object { L ("  " + $_.Name + "  " + $_.Length) }
L ("QCDX Start = " + (Get-ItemProperty -Path $svcPath).Start)

L "=== FIX-COPY OK ==="
