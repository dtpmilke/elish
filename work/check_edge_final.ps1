# check_edge_final.ps1
$gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpu) {
    Write-Host "Edge GPU Process is RUNNING:"
    Write-Host "PID: $($gpu.ProcessId)"
    Write-Host "Cmd: $($gpu.CommandLine)"
} else {
    Write-Host "No GPU process"
}
