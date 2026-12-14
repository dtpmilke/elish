Write-Host "--- GTA ---"
Get-Process gta-vc -EA SilentlyContinue | Format-Table Id,CPU,WorkingSet64,MainWindowTitle,Responding -AutoSize
if (Test-Path C:\elish\vc_exit.txt) { Write-Host "EXIT: $(Get-Content C:\elish\vc_exit.txt -Raw)" }
Write-Host "--- ENUM ---"
if (Test-Path C:\elish\enum_out.txt) { Get-Content C:\elish\enum_out.txt | Select-Object -First 20 }
Write-Host "--- CAPTURE SCRIPT ---"
if (Test-Path C:\elish\capture_screen.ps1) { Get-Content C:\elish\capture_screen.ps1 | Select-Object -First 20 }
Write-Host "--- PNPUTIL ---"
$out = & pnputil /restart-device "ACPI\QCOM0597\0" 2>&1
$out | ForEach-Object { Write-Host $_ }
Write-Host "PNPUTIL EXIT: $LASTEXITCODE"
