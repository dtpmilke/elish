$ErrorActionPreference = 'Stop'
$bkDrv = 'C:\elish\pkg\backup_elishpcie\elishpcie.orig.sys'
$hBk = (Get-FileHash -Algorithm SHA256 $bkDrv).Hash
Write-Host "BACKUP_SHA256=$hBk"
if ($hBk -ne 'B5780F993414DC08413A69984F0AD00AD4F5ACEF90881D1B982CD03BAD5DF1E9') {
    throw "STOP: backup SHA256 mismatch ($hBk)"
}
$newDrv = 'C:\elish\pkg\elishpcie-diag.signed.sys'
$hNew = (Get-FileHash -Algorithm SHA256 $newDrv).Hash
if ($hNew -ne '86985756C87CB410C8A69729A8F2213591EFC26709CF80A295EDE5063E158ED6') {
    throw "STOP: diag driver SHA256 mismatch ($hNew)"
}
& sc.exe stop elishpcie 2>$null | Out-Null
Start-Sleep 1
$liveDrv = "$env:SystemRoot\System32\drivers\elishpcie.sys"
Copy-Item -Path $newDrv -Destination $liveDrv -Force
$hLive = (Get-FileHash -Algorithm SHA256 $liveDrv).Hash
Write-Host "DEPLOYED_SHA256=$hLive"
