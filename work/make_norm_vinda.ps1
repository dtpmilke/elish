# make_norm_vinda.ps1 - Tuning Windows 11 for instant, snappy desktop performance

Write-Host "=== [1/5] Instant Window Actions (Zero Animation Lag) ==="
$userHives = Get-ChildItem 'Registry::HKEY_USERS' | Where-Object { $_.PSChildName -match '^S-1-5-21-\d+-\d+-\d+-\d+$' }
$hives = @('HKCU:')
foreach ($uh in $userHives) {
    $hives += "Registry::HKEY_USERS\$($uh.PSChildName)"
}

foreach ($h in $hives) {
    # 1. Disable window minimize/restore zoom animations (makes windows pop open/close instantly)
    if (-not (Test-Path "$h\Control Panel\Desktop\WindowMetrics")) {
        New-Item -Path "$h\Control Panel\Desktop\WindowMetrics" -Force | Out-Null
    }
    Set-ItemProperty -Path "$h\Control Panel\Desktop\WindowMetrics" -Name 'MinAnimate' -Value '0' -ErrorAction SilentlyContinue

    # 2. Instant menu popups (0 ms delay)
    Set-ItemProperty -Path "$h\Control Panel\Desktop" -Name 'MenuShowDelay' -Value '0' -ErrorAction SilentlyContinue
    Set-ItemProperty -Path "$h\Control Panel\Desktop" -Name 'ForegroundLockTimeout' -Value 0 -Type DWord -ErrorAction SilentlyContinue

    # 3. Taskbar & Explorer instant responses
    if (-not (Test-Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced")) {
        New-Item -Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" -Force | Out-Null
    }
    Set-ItemProperty -Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" -Name 'TaskbarAnimations' -Value 0 -Type DWord -ErrorAction SilentlyContinue
    Set-ItemProperty -Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" -Name 'ExtendedUIHoverTime' -Value 1 -Type DWord -ErrorAction SilentlyContinue

    # 4. Turn off system-wide UI animation effects (Settings -> Accessibility -> Visual Effects)
    if (-not (Test-Path "$h\Control Panel\Accessibility")) {
        New-Item -Path "$h\Control Panel\Accessibility" -Force | Out-Null
    }
    Set-ItemProperty -Path "$h\Control Panel\Accessibility" -Name 'DynamicScrollbars' -Value 0 -Type DWord -ErrorAction SilentlyContinue

    # 5. Disable GameDVR background hooks on windows
    if (-not (Test-Path "$h\System\GameConfigStore")) {
        New-Item -Path "$h\System\GameConfigStore" -Force | Out-Null
    }
    Set-ItemProperty -Path "$h\System\GameConfigStore" -Name 'GameDVR_Enabled' -Value 0 -Type DWord -ErrorAction SilentlyContinue
}

Write-Host "=== [2/5] System-wide GameDVR & DWM Latency Tweaks ==="
if (-not (Test-Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\GameDVR')) {
    New-Item -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\GameDVR' -Force | Out-Null
}
Set-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\GameDVR' -Name 'AllowGameDVR' -Value 0 -Type DWord

Write-Host "=== [3/5] Memory Management & I/O Priority ==="
# Prevent system cache thrashing and optimize I/O
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management' -Name 'ClearPageFileAtShutdown' -Value 0 -Type DWord -ErrorAction SilentlyContinue
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management' -Name 'LargeSystemCache' -Value 0 -Type DWord -ErrorAction SilentlyContinue

Write-Host "=== [4/5] Background App & Telemetry Silencing ==="
# Stop Windows Consumer Features (auto-installing candy crush / promo apps)
if (-not (Test-Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\CloudContent')) {
    New-Item -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\CloudContent' -Force | Out-Null
}
Set-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\CloudContent' -Name 'DisableWindowsConsumerFeatures' -Value 1 -Type DWord

Write-Host "=== [5/5] Restarting DWM and Explorer to activate instant UI ==="
Stop-Process -Name StartMenuExperienceHost, SystemSettings, TextInputHost -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500
Stop-Process -Name explorer, dwm -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

Write-Host "Norm Vinda optimizations successfully applied!"
