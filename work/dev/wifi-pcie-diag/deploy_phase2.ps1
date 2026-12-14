$ErrorActionPreference = 'Stop'
$bkDir = 'C:\elish\pkg\backup_elishpcie'
New-Item -ItemType Directory -Force -Path $bkDir | Out-Null
$origDrv = "$env:SystemRoot\System32\drivers\elishpcie.sys"
$bkDrv = Join-Path $bkDir 'elishpcie.orig.sys'
$newDrv = 'C:\elish\pkg\elishpcie-diag.signed.sys'
if (-not (Test-Path $bkDrv)) {
    Copy-Item -Path $origDrv -Destination $bkDrv
}
$hBk = (Get-FileHash -Algorithm SHA256 $bkDrv).Hash
Write-Host "BACKUP_SHA256=$hBk"
if ($hBk -ne 'B5780F993414DC08413A69984F0AD00AD4F5ACEF90881D1B982CD03BAD5DF1E9') {
    throw "STOP: backup SHA256 mismatch ($hBk)"
}
& sc.exe stop elishpcie 2>$null | Out-Null
Start-Sleep 1
Copy-Item -Path $newDrv -Destination $origDrv -Force
$hLive = (Get-FileHash -Algorithm SHA256 $origDrv).Hash
Write-Host "DEPLOYED_SHA256=$hLive"
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\elish\pkg\smoke_phase2.ps1'
