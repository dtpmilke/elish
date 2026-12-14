# test_youtube_playback.ps1
Write-Host "Navigating Edge to YouTube test video..."
$url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
Start-Process "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -ArgumentList $url

Start-Sleep -Seconds 8

# Check GPU engine utilization
Write-Host "`n=== GPU ENGINE UTILIZATION DURING PLAYBACK ==="
$counters = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
if ($counters) {
    $active = $counters.CounterSamples | Where-Object { $_.CookedValue -gt 0 }
    $active | Select-Object InstanceName, CookedValue | Format-Table -AutoSize | Out-String | Write-Host
}

# Take screenshot
& "C:\elish\take_user_now.ps1"
