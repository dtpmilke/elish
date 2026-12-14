# verify_edge_playback.ps1
Write-Output "=== Launching Edge via User Session ==="
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process ''C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'' -ArgumentList ''--disable-features=DirectCompositionVideoOverlays,UseOverlaysForVideo --enable-gpu-rasterization --enable-zero-copy https://www.youtube.com/watch?v=aqz-KE-bpKQ''"'
Register-ScheduledTask -TaskName 'elish-verify-edge' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-verify-edge'

Start-Sleep -Seconds 6
Unregister-ScheduledTask -TaskName 'elish-verify-edge' -Confirm:$false -ErrorAction SilentlyContinue

Write-Output "=== Inspecting Edge GPU Process ==="
$gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpu) {
    Write-Output "GPU Process ID: $($gpu.ProcessId)"
    Write-Output "GPU Process CommandLine: $($gpu.CommandLine)"
    $crashMatch = [regex]::Match($gpu.CommandLine, '--gpu-recent-crash-count=(\d+)')
    if ($crashMatch.Success) {
        Write-Output "Recent Crash Count: $($crashMatch.Groups[1].Value)"
    } else {
        Write-Output "Recent Crash Count: 0 (No crash flag passed)"
    }
    $glDisabled = $gpu.CommandLine -match '--use-gl=disabled'
    Write-Output "GL Disabled: $glDisabled"
} else {
    Write-Output "No GPU process found"
}

Write-Output "=== Checking System CPU Load & GPU Stability ==="
Start-Sleep -Seconds 4
$cpu = (Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples.CookedValue
Write-Output "Total CPU Load: $([math]::Round($cpu, 1))%"

$gpuAfter = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpuAfter) {
    Write-Output "GPU Process PID after 4s: $($gpuAfter.ProcessId) (Same PID = Stable!)"
}
