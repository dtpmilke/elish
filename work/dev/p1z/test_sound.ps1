try {
    $player = New-Object System.Media.SoundPlayer "C:\Windows\Media\Alarm01.wav"
    $player.Load()
    Write-Output "SoundPlayer loaded successfully: IsLoadCompleted=$($player.IsLoadCompleted)"
    $player.Play()
    Start-Sleep -Seconds 2
    $player.Stop()
    Write-Output "Playback call completed with 0 errors!"
} catch {
    Write-Output "Playback error: $($_.Exception.Message)"
}
