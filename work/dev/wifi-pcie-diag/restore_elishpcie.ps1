$ErrorActionPreference = 'Stop'
& sc.exe stop elishpcie 2>$null | Out-Null
Start-Sleep 1
$bkDrv = 'C:\elish\pkg\backup_elishpcie\elishpcie.orig.sys'
$liveDrv = "$env:SystemRoot\System32\drivers\elishpcie.sys"
Copy-Item -Path $bkDrv -Destination $liveDrv -Force
$h = (Get-FileHash -Algorithm SHA256 $liveDrv).Hash
Write-Host "RESTORED_ELISHPCIE_SHA256=$h"
if ($h -ne 'B5780F993414DC08413A69984F0AD00AD4F5ACEF90881D1B982CD03BAD5DF1E9') {
    throw "Restore hash mismatch: $h"
}
& schtasks.exe /Delete /TN \elish\WiFiPcieModes /F
Write-Host "Mode=$((Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie -Name Mode).Mode)"
$netClass = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}'
$netKey = Get-ChildItem $netClass | Where-Object { $_.PSChildName -match '^\d{4}$' } | Where-Object {
    (Get-ItemProperty $_.PSPath -EA SilentlyContinue).ComponentId -match 'VEN_17CB&DEV_1101'
} | Select-Object -First 1 -ExpandProperty PSPath
Write-Host "ASPMValue=$((Get-ItemProperty $netKey -Name ASPMValue).ASPMValue)"
