# run_dxdiag.ps1
Write-Host "Running dxdiag..."
Start-Process "dxdiag.exe" -ArgumentList "/t C:\elish\dxdiag.txt" -Wait
Start-Sleep -Seconds 2

if (Test-Path 'C:\elish\dxdiag.txt') {
    Get-Content 'C:\elish\dxdiag.txt' | Select-String -Pattern 'Card name|Display Memory|Dedicated Memory|Shared Memory|Driver Version|Feature Levels' -Context 0,2 | 
        Format-Table -AutoSize | Out-String | Write-Host
}
