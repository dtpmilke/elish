# test_1080p.ps1
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
Remove-Item "C:\elish\edge.log" -Force -ErrorAction SilentlyContinue

$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $json = Get-Content $lsPath -Raw | ConvertFrom-Json
    $json.variations_crash_streak = 0
    $json | ConvertTo-Json -Depth 32 | Set-Content $lsPath -Encoding UTF8
}

$flags = "--enable-logging --v=1 --log-file=C:\elish\edge.log --disable-accelerated-video-decode --disable-features=DCompPresenter,DirectCompositionVideoOverlays,UseOverlaysForVideo --disable-direct-composition --enable-gpu-rasterization"
# A standard 1080p video
$url = "https://www.youtube.com/watch?v=M7lc1UVf-VE"

Write-Output "=== Launching Edge 1080p test ==="
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"Start-Process 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' -ArgumentList '$flags $url'`""
Register-ScheduledTask -TaskName 'elish-1080p-test' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-1080p-test'

Start-Sleep -Seconds 6
Unregister-ScheduledTask -TaskName 'elish-1080p-test' -Confirm:$false -ErrorAction SilentlyContinue

for ($i = 1; $i -le 15; $i++) {
    Start-Sleep -Seconds 1
    $gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
    if ($gpu) {
        $c = 0
        $m = [regex]::Match($gpu.CommandLine, '--gpu-recent-crash-count=(\d+)')
        if ($m.Success) { $c = $m.Groups[1].Value }
        $glOff = $gpu.CommandLine -match '--use-gl=disabled'
        Write-Output "[$i s] GPU PID: $($gpu.ProcessId), CrashCount: $c, GL Disabled: $glOff"
    } else {
        Write-Output "[$i s] No GPU process"
    }
}
