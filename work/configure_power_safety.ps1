$ErrorActionPreference = 'Continue'

Write-Host "=== CONFIGURING POWER SAFETY FOR C-PHY PANEL ==="

# 1. Power Button Action: 0 = Do Nothing
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS PBUTTONACTION 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS PBUTTONACTION 0
Write-Host "PBUTTONACTION set to 0 (Do Nothing)"

# 2. Sleep Button Action: 0 = Do Nothing
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS SBUTTONACTION 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS SBUTTONACTION 0
Write-Host "SBUTTONACTION set to 0 (Do Nothing)"

# 3. Lid Close Action: 0 = Do Nothing
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
Write-Host "LIDACTION set to 0 (Do Nothing)"

# 4. Console Lock Display Off Timeout (VIDEOCONLOCK: 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c): 0 = Never
powercfg /setacvalueindex SCHEME_CURRENT SUB_VIDEO 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_VIDEO 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c 0
Write-Host "VIDEOCONLOCK set to 0 (Never turn off display on lock screen)"

# 5. Display & Sleep idle timeouts: 0 = Never
powercfg /change monitor-timeout-ac 0
powercfg /change monitor-timeout-dc 0
powercfg /change standby-timeout-ac 0
powercfg /change standby-timeout-dc 0
powercfg /change hibernate-timeout-ac 0
powercfg /change hibernate-timeout-dc 0
Write-Host "Display and Standby idle timeouts set to 0"

# 6. Activate scheme
powercfg /setactive SCHEME_CURRENT
Write-Host "Power scheme refreshed and active."

# 7. Disable screen saver in user profile
Set-ItemProperty -Path 'HKCU:\Control Panel\Desktop' -Name ScreenSaveActive -Value '0' -ErrorAction SilentlyContinue
Set-ItemProperty -Path 'HKCU:\Control Panel\Desktop' -Name ScreenSaverIsSecure -Value '0' -ErrorAction SilentlyContinue
Set-ItemProperty -Path 'HKCU:\Control Panel\Desktop' -Name ScreenSaveTimeOut -Value '0' -ErrorAction SilentlyContinue
Write-Host "Screen saver disabled."

Write-VolumeCache C | Out-Null
Write-Host "Volume cache flushed."
