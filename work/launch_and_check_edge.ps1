# launch_and_check_edge.ps1
Write-Host "Launching Edge..."
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process ''C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'' -ArgumentList ''https://www.youtube.com''"'
Register-ScheduledTask -TaskName 'elish-start-edge' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-start-edge'
Start-Sleep -Seconds 5
Unregister-ScheduledTask -TaskName 'elish-start-edge' -Confirm:$false -ErrorAction SilentlyContinue

Write-Host "`n=== EDGE GPU PROCESS STATUS ==="
$gpuProc = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpuProc) {
    Write-Host "GPU PID: $($gpuProc.ProcessId)"
    Write-Host "CommandLine: $($gpuProc.CommandLine)"
} else {
    Write-Host "No GPU process found! All Edge processes:"
    Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Select-Object ProcessId, CommandLine | Format-Table -AutoSize | Out-String | Write-Host
}
