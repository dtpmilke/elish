# test_software_decode.ps1
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

# Reset crash streak
$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $json = Get-Content $lsPath -Raw | ConvertFrom-Json
    $json.variations_crash_streak = 0
    $json | ConvertTo-Json -Depth 32 | Set-Content $lsPath -Encoding UTF8
}

$flags = "--disable-accelerated-video-decode --disable-features=DirectCompositionVideoOverlays,UseOverlaysForVideo --enable-gpu-rasterization --enable-zero-copy"
$url = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"

Write-Output "=== Launching Edge with Flags ==="
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"Start-Process 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' -ArgumentList '$flags $url'`""
Register-ScheduledTask -TaskName 'elish-sw-test' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-sw-test'

Start-Sleep -Seconds 6
Unregister-ScheduledTask -TaskName 'elish-sw-test' -Confirm:$false -ErrorAction SilentlyContinue

for ($i = 1; $i -le 10; $i++) {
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
