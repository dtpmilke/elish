# check_edge_media.ps1
# Check Edge windows and tabs
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes

$edgeProcs = Get-Process -Name "msedge" -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle }
foreach ($p in $edgeProcs) {
    Write-Host "Edge Window PID $($p.Id): '$($p.MainWindowTitle)'"
}

# Check CPU usage of msedge processes
Write-Host "`n=== EDGE CPU USAGE ==="
Get-Process -Name "msedge" | Select-Object Id, CPU, WS | Sort-Object CPU -Descending | Format-Table -AutoSize | Out-String | Write-Host
