# capture_edge_log.ps1
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
Remove-Item "C:\elish\edge.log" -Force -ErrorAction SilentlyContinue

$flags = "--enable-logging --v=1 --log-file=C:\elish\edge.log --disable-features=DirectCompositionVideoOverlays,UseOverlaysForVideo"
$url = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"

Write-Output "=== Launching Edge with logging ==="
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"Start-Process 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' -ArgumentList '$flags $url'`""
Register-ScheduledTask -TaskName 'elish-edge-log' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-edge-log'

Start-Sleep -Seconds 10
Unregister-ScheduledTask -TaskName 'elish-edge-log' -Confirm:$false -ErrorAction SilentlyContinue

if (Test-Path "C:\elish\edge.log") {
    Write-Output "=== Edge Log Captured (Size: $((Get-Item 'C:\elish\edge.log').Length) bytes) ==="
    $lines = Get-Content "C:\elish\edge.log"
    $lines | Select-String -Pattern "error|fail|gpu|d3d|watchdog|crash|context_lost" -CaseSensitive:$false | Select-Object -Last 30 | Out-String | Write-Output
} else {
    Write-Output "edge.log was not created"
}
