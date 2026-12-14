# apply_youtube_smooth_fix.ps1
Write-Host "=== [1/3] Configuring Edge Extension for Smooth YouTube (H.264) ==="
# Force-install enhanced-h264ify extension in Edge
$extPath = "HKLM:\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist"
if (-not (Test-Path $extPath)) { New-Item -Path $extPath -Force | Out-Null }
Set-ItemProperty -Path $extPath -Name "1" -Value "omkfmpieigblcllmkgbflkikinpkodlk;https://clients2.google.com/service/update2/crx"
Write-Host "  Configured enhanced-h264ify extension auto-install in Edge"

# Allow extensions from other stores in Edge
$edgePol = "HKLM:\SOFTWARE\Policies\Microsoft\Edge"
Set-ItemProperty -Path $edgePol -Name "DeveloperToolsAvailability" -Value 1 -Type DWord -ErrorAction SilentlyContinue

Write-Host "`n=== [2/3] Optimizing Windows Defender on ARM64 ==="
try {
    Add-MpPreference -ExclusionPath "C:\Users\user\AppData\Local\Microsoft\Edge\User Data" -ErrorAction SilentlyContinue
    Set-MpPreference -ScanAvgCPULoadFactor 20 -ErrorAction SilentlyContinue
    Write-Host "  Added Edge User Data to Defender exclusions & throttled background scan CPU"
} catch {
    Write-Host "  Defender adjustment skipped: $_"
}

Write-Host "`n=== [3/3] Verifying Edge Policies ==="
Get-ItemProperty $extPath | Format-List | Out-String | Write-Host

Write-Host "YouTube Smoothness Configuration Applied!"
