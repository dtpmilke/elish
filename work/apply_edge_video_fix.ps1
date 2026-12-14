# apply_edge_video_fix.ps1
Write-Host "=== [1/3] Terminating Edge to Update Local State ==="
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (-not (Test-Path $lsPath)) {
    Write-Error "Local State not found at $lsPath"
    exit 1
}

# Read and parse JSON
$json = Get-Content $lsPath -Raw | ConvertFrom-Json

# 1. Reset crash streak
$json.variations_crash_streak = 0

# 2. Configure enabled_labs_experiments under browser
if (-not $json.browser) {
    $json | Add-Member -MemberType NoteProperty -Name "browser" -Value (New-Object PSObject)
}

# Experiments:
# disable-accelerated-video-decode@2 = Disable Hardware Video Decode (prevents D3D11 video decoder crashes on Adreno)
# enable-gpu-rasterization@1 = Enable GPU Rasterization (smooth 120Hz scrolling & UI)
$experiments = @(
    "disable-accelerated-video-decode@2",
    "enable-gpu-rasterization@1"
)

if ($json.browser.enabled_labs_experiments) {
    $json.browser.enabled_labs_experiments = $experiments
} else {
    $json.browser | Add-Member -MemberType NoteProperty -Name "enabled_labs_experiments" -Value $experiments -Force
}

# Save back to Local State
$json | ConvertTo-Json -Depth 32 | Set-Content $lsPath -Encoding UTF8
Write-Host "  Configured disable-accelerated-video-decode@2 & enable-gpu-rasterization@1 in Local State"

Write-Host "`n=== [2/3] Launching Edge to Verify Clean GPU Start ==="
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process ''C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'' -ArgumentList ''https://www.youtube.com''"'
Register-ScheduledTask -TaskName 'elish-start-edge-v2' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-start-edge-v2'
Start-Sleep -Seconds 6
Unregister-ScheduledTask -TaskName 'elish-start-edge-v2' -Confirm:$false -ErrorAction SilentlyContinue

Write-Host "`n=== [3/3] Inspecting Edge GPU Process ==="
$gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpu) {
    Write-Host "GPU PID: $($gpu.ProcessId)"
    Write-Host "CommandLine: $($gpu.CommandLine)"
    $crashMatch = [regex]::Match($gpu.CommandLine, '--gpu-recent-crash-count=(\d+)')
    if ($crashMatch.Success) {
        Write-Host "Current Crash Count: $($crashMatch.Groups[1].Value)"
    }
} else {
    Write-Host "No GPU process found"
}
