$ErrorActionPreference = 'Stop'
$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
$origMode = (Get-ItemProperty $pcieSvc -Name Mode).Mode
& sc.exe stop elishpcie 2>$null | Out-Null
Start-Sleep 1
$n0 = if (Test-Path $pcieLog) { (Get-Content $pcieLog).Count } else { 0 }
try {
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value 0x400 -Type DWord
    & sc.exe start elishpcie
    if ($LASTEXITCODE -ne 0) { throw "sc start failed $LASTEXITCODE" }
    Start-Sleep 1
    & sc.exe stop elishpcie | Out-Null
    Start-Sleep 1
} finally {
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value ([int]$origMode) -Type DWord
}
Get-Content $pcieLog | Select-Object -Skip $n0
