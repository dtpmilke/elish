$ErrorActionPreference = 'Stop'
$dir = 'C:\elish\pkg\wifi_diag_out\phase2'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
$origMode = (Get-ItemProperty $pcieSvc -Name Mode).Mode

function Run-One([int]$m, [string]$outFile) {
    & sc.exe stop elishpcie 2>$null | Out-Null
    Start-Sleep 1
    $n0 = if (Test-Path $pcieLog) { (Get-Content $pcieLog).Count } else { 0 }
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value $m -Type DWord
    & sc.exe start elishpcie
    if ($LASTEXITCODE -ne 0) { throw "sc start $m failed $LASTEXITCODE" }
    Start-Sleep 1
    & sc.exe stop elishpcie | Out-Null
    Start-Sleep 1
    Get-Content $pcieLog | Select-Object -Skip $n0 | Set-Content -Path $outFile -Encoding utf8
}

try {
    Run-One 0x80 (Join-Path $dir 'pmic_dump.log')
    Run-One 0x400 (Join-Path $dir 'pre_m400.log')
} finally {
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value ([int]$origMode) -Type DWord
}
Write-Host "SMOKE_OK origMode=$origMode"
