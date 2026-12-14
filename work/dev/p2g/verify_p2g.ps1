$ErrorActionPreference = 'Continue'
Write-Host "=== QCDXKM8250 Hash ==="
Get-FileHash 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys' -Algorithm SHA1 | Format-List

Write-Host "=== Services ==="
Get-Service QCDX, elishbl | Format-Table -AutoSize

Write-Host "=== Bridge Process & Task ==="
Get-Process ElishBrightnessSync -EA SilentlyContinue | Format-Table -AutoSize
Get-ScheduledTask -TaskName 'elish-brightness-sync' -EA SilentlyContinue | Select-Object TaskName, State | Format-Table -AutoSize

Write-Host "=== elishbl.log tail ==="
if (Test-Path C:\Windows\elishbl.log) {
    Get-Content C:\Windows\elishbl.log -Tail 30
} else {
    Write-Host "C:\Windows\elishbl.log not found"
}
