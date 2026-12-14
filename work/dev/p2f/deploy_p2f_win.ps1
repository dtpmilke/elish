$ErrorActionPreference = 'Stop'
$dir = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$drv = Join-Path $dir 'qcdxkm8250.sys'
$bak = Join-Path $dir 'qcdxkm8250.sys.p2e.bak'
$new = 'C:\elish\pkg\qcdxkm8250-p2f.sys'

$oldHash = (Get-FileHash $drv -Algorithm SHA1).Hash
Write-Host "Live SHA1: $oldHash"
if ($oldHash -ne '2F1C344375B1D21D31A7962BE9600D0A1F539FB2') {
    throw "Unexpected live SHA1: $oldHash"
}
$newHash = (Get-FileHash $new -Algorithm SHA1).Hash
if ($newHash -ne 'ED1FD62C9A2C324FD6B354FAEEC3C0E8D694858D') {
    throw "Unexpected staged SHA1: $newHash"
}

takeown /F $drv /A | Out-Host
icacls $drv /grant "Administrators:F" "SYSTEM:F" | Out-Host
if (Test-Path $bak) { Remove-Item $bak -Force }
Move-Item $drv $bak -Force
Copy-Item $new $drv -Force
icacls $drv /grant "SYSTEM:RX" "Administrators:RX" | Out-Host

$written = (Get-FileHash $drv -Algorithm SHA1).Hash
Write-Host "Written SHA1: $written"
if ($written -ne $newHash) { throw "Post-copy SHA1 mismatch!" }
Write-Host "DEPLOY_P2F_OK"
