# test_edge_gpu.ps1
param([string]$Flags = "")

Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

Write-Output "=== Launching Edge with Flags: '$Flags' ==="
$cmd = "`"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`" $Flags https://www.youtube.com/watch?v=aqz-KE-bpKQ"

$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"$cmd`""
Register-ScheduledTask -TaskName 'elish-test-edge' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-test-edge'

# Monitor GPU process for 15 seconds
for ($i = 1; $i -le 15; $i++) {
    Start-Sleep -Seconds 1
    $gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
    if ($gpu) {
        $crashCount = "0"
        $m = [regex]::Match($gpu.CommandLine, '--gpu-recent-crash-count=(\d+)')
        if ($m.Success) { $crashCount = $m.Groups[1].Value }
        $useGl = "normal"
        if ($gpu.CommandLine -match '--use-gl=disabled') { $useGl = "disabled" }
        Write-Output "[$i s] GPU PID: $($gpu.ProcessId), Crashes: $crashCount, GL: $useGl"
    } else {
        Write-Output "[$i s] GPU PID: None"
    }
}

Unregister-ScheduledTask -TaskName 'elish-test-edge' -Confirm:$false -ErrorAction SilentlyContinue
