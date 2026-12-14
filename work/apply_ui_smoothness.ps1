# apply_ui_smoothness.ps1

Write-Host "=== [1/4] Optimizing GPU Registry Settings ==="
# 1. Remove FlushTLBOnEverySubmit (causes GPU pipeline stalls on every frame)
Remove-ItemProperty -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'FlushTLBOnEverySubmit' -ErrorAction SilentlyContinue
Set-ItemProperty -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'FlushTLBOnEverySubmit' -Value 0 -Type DWord

# 2. Re-enable GPU System Cache (LLC)
Set-ItemProperty -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'EnableSystemCache' -Value 1 -Type DWord
Set-ItemProperty -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name 'EnableSysCacheForGpuhtw' -Value 1 -Type DWord

# 3. Restore UBWC with verified DDRHighestBankBit = 15
Set-ItemProperty -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -Name 'UBWCEnable' -Value 1 -Type DWord
Set-ItemProperty -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -Name 'DDRHighestBankBit' -Value 15 -Type DWord
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002' -Name 'UBWCEnable' -Value 1 -Type DWord
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003' -Name 'UBWCEnable' -Value 1 -Type DWord

Write-Host "=== [2/4] Optimizing UI & Menu Responsiveness ==="
# Find all logged-in interactive user hives in HKEY_USERS
$userHives = Get-ChildItem 'Registry::HKEY_USERS' | Where-Object { $_.PSChildName -match '^S-1-5-21-\d+-\d+-\d+-\d+$' }
$hives = @('HKCU:')
foreach ($uh in $userHives) {
    $hives += "Registry::HKEY_USERS\$($uh.PSChildName)"
}

foreach ($h in $hives) {
    # MenuShowDelay: Reduce from 400ms to 20ms (instant popup menus)
    if (Test-Path "$h\Control Panel\Desktop") {
        Set-ItemProperty -Path "$h\Control Panel\Desktop" -Name 'MenuShowDelay' -Value '20' -ErrorAction SilentlyContinue
        Set-ItemProperty -Path "$h\Control Panel\Desktop" -Name 'ForegroundLockTimeout' -Value 0 -Type DWord -ErrorAction SilentlyContinue
    }
    # Taskbar hover and responsiveness
    if (-not (Test-Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced")) {
        New-Item -Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" -Force | Out-Null
    }
    Set-ItemProperty -Path "$h\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" -Name 'ExtendedUIHoverTime' -Value 1 -Type DWord -ErrorAction SilentlyContinue

    # Disable Bing web search in Start menu / Search flyout
    if (-not (Test-Path "$h\Software\Microsoft\Windows\CurrentVersion\Search")) {
        New-Item -Path "$h\Software\Microsoft\Windows\CurrentVersion\Search" -Force | Out-Null
    }
    Set-ItemProperty -Path "$h\Software\Microsoft\Windows\CurrentVersion\Search" -Name 'BingSearchEnabled' -Value 0 -Type DWord -ErrorAction SilentlyContinue
    Set-ItemProperty -Path "$h\Software\Microsoft\Windows\CurrentVersion\Search" -Name 'CortanaConsent' -Value 0 -Type DWord -ErrorAction SilentlyContinue
}

Write-Host "=== [3/4] System-wide Search Policies ==="
if (-not (Test-Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search')) {
    New-Item -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search' -Force | Out-Null
}
Set-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search' -Name 'DisableWebSearch' -Value 1 -Type DWord
Set-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search' -Name 'ConnectedSearchUseWeb' -Value 0 -Type DWord

Write-Host "=== [4/4] CPU Burst Responsiveness (PowerCFG EPP) ==="
powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFEPP 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFEPP 25
powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFINCPERF 1
powercfg /setactive SCHEME_CURRENT

Write-Host "Restarting DWM, Explorer, and TextInputHost to apply settings..."
Stop-Process -Name TextInputHost, TabTip, StartMenuExperienceHost, SystemSettings -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500
Stop-Process -Name dwm -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

Write-Host "UI Smoothness Optimizations Applied Successfully!"
