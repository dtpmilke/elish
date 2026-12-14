# restart_edge_with_ext.ps1
Write-Host "Restarting Edge to load extension..."
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Start-Process ''C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'' -ArgumentList ''https://www.youtube.com''"'
Register-ScheduledTask -TaskName 'elish-start-edge' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-start-edge'
Start-Sleep -Seconds 6
Unregister-ScheduledTask -TaskName 'elish-start-edge' -Confirm:$false -ErrorAction SilentlyContinue

# Check extensions directory
$extDir = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Default\Extensions\omkfmpieigblcllmkgbflkikinpkodlk"
if (Test-Path $extDir) {
    Write-Host "SUCCESS: enhanced-h264ify extension is INSTALLED in Edge!"
    Get-ChildItem $extDir | Select-Object Name | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "Extension folder not yet created or downloading in background..."
}
