$ErrorActionPreference = 'Stop'
$bkDrv = 'C:\elish\pkg\backup_elishpcie\elishpcie.orig.sys'
$hBk = (Get-FileHash -Algorithm SHA256 $bkDrv).Hash
Write-Host "BACKUP_SHA256=$hBk"
if ($hBk -ne 'B5780F993414DC08413A69984F0AD00AD4F5ACEF90881D1B982CD03BAD5DF1E9') {
    throw "STOP: backup SHA256 mismatch ($hBk)"
}
$newDrv = 'C:\elish\pkg\elishpcie-diag.signed.sys'
& sc.exe stop elishpcie 2>$null | Out-Null
Start-Sleep 1
$liveDrv = "$env:SystemRoot\System32\drivers\elishpcie.sys"
Copy-Item -Path $newDrv -Destination $liveDrv -Force
$hLive = (Get-FileHash -Algorithm SHA256 $liveDrv).Hash
Write-Host "DEPLOYED_SHA256=$hLive"

$dir = 'C:\elish\pkg\wifi_diag_out\phase2c'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
$origMode = (Get-ItemProperty $pcieSvc -Name Mode).Mode
$n0 = if (Test-Path $pcieLog) { (Get-Content $pcieLog).Count } else { 0 }
try {
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value 0x400 -Type DWord
    & sc.exe start elishpcie
    if ($LASTEXITCODE -ne 0) { throw "sc start 0x400 failed $LASTEXITCODE" }
    Start-Sleep 1
    & sc.exe stop elishpcie | Out-Null
    Start-Sleep 1
    Get-Content $pcieLog | Select-Object -Skip $n0 | Set-Content -Path (Join-Path $dir 'pre_m400.log') -Encoding utf8
} finally {
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value ([int]$origMode) -Type DWord
}
Write-Host "SMOKE_P2C_OK"
