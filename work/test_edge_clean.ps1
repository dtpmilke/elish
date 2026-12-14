# test_edge_clean.ps1
Write-Host "Killing any running msedge processes..."
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

Write-Host "Starting msedge cleanly..."
$p = Start-Process "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -ArgumentList "about:blank" -PassThru
Start-Sleep -Seconds 3

Write-Host "Checking new Edge GPU process..."
$gpuProc = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpuProc) {
    Write-Host "New GPU process PID: $($gpuProc.ProcessId)"
    Write-Host "CommandLine: $($gpuProc.CommandLine)"
} else {
    Write-Host "No GPU process found! Listing all msedge processes:"
    Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Select-Object ProcessId, CommandLine | Format-Table -AutoSize | Out-String | Write-Host
}
