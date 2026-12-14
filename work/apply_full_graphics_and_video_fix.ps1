# apply_full_graphics_and_video_fix.ps1
Write-Output "=== 1. Disabling Multiplane Overlays (MPO) in DWM ==="
$dwmKey = "HKLM:\SOFTWARE\Microsoft\Windows\Dwm"
if (-not (Test-Path $dwmKey)) { New-Item -Path $dwmKey -Force | Out-Null }
Set-ItemProperty -Path $dwmKey -Name "OverlayTestMode" -Value 5 -Type DWord -Force
Set-ItemProperty -Path $dwmKey -Name "OverlayMinFPS" -Value 0 -Type DWord -Force
Write-Output "DWM OverlayTestMode set to 5 (MPO disabled system-wide)"

Write-Output "=== 2. Configuring Edge Policy for enhanced-h264ify ==="
$extKey = "HKLM:\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist"
if (-not (Test-Path $extKey)) { New-Item -Path $extKey -Force | Out-Null }
Set-ItemProperty -Path $extKey -Name "1" -Value "omkfmpieigblcllmkgbflkikinpkodlk;https://edge.microsoft.com/extensionwebstorebase/v1/crx" -Force
Write-Output "Edge ExtensionInstallForcelist configured with enhanced-h264ify"

Write-Output "=== 3. Updating Edge Shortcuts with Anti-MPO Flags ==="
$wsh = New-Object -ComObject WScript.Shell
$flags = "--disable-features=DirectCompositionVideoOverlays,UseOverlaysForVideo --enable-gpu-rasterization --enable-zero-copy"

$shortcutPaths = @(
    "C:\Users\Public\Desktop\Microsoft Edge.lnk",
    "C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Microsoft Edge.lnk"
)
# Add user specific paths if they exist
$userDesktop = "C:\Users\user\Desktop\Microsoft Edge.lnk"
if (Test-Path $userDesktop) { $shortcutPaths += $userDesktop }
$userStart = "C:\Users\user\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Microsoft Edge.lnk"
if (Test-Path $userStart) { $shortcutPaths += $userStart }
$userTaskbar = "C:\Users\user\AppData\Roaming\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\Microsoft Edge.lnk"
if (Test-Path $userTaskbar) { $shortcutPaths += $userTaskbar }

foreach ($lnk in $shortcutPaths) {
    if (Test-Path $lnk) {
        try {
            $sc = $wsh.CreateShortcut($lnk)
            $sc.Arguments = $flags
            $sc.Save()
            Write-Output "Updated shortcut: $lnk with flags: $flags"
        } catch {
            Write-Output "Failed to update $($lnk)"
        }
    }
}

Write-Output "=== 4. Resetting Edge Crash Count and Starting Fresh ==="
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $json = Get-Content $lsPath -Raw | ConvertFrom-Json
    $json.variations_crash_streak = 0
    if ($json.browser) {
        $json.browser.enabled_labs_experiments = @("enable-gpu-rasterization@1")
    }
    $json | ConvertTo-Json -Depth 32 | Set-Content $lsPath -Encoding UTF8
    Write-Output "Reset variations_crash_streak in Local State"
}

Write-Output "=== 5. Restarting DWM to apply MPO disablement ==="
Stop-Process -Name "dwm" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
$dwmProc = Get-Process dwm -ErrorAction SilentlyContinue
Write-Output "DWM restarted with PID: $($dwmProc.Id)"
