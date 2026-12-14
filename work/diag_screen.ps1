Write-Host "=== DRIVERS ==="
Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX' or Name='elishbl' or Name='nvtbb'" | Select-Object Name, State, Status | Format-Table -AutoSize

Write-Host "=== PNP DEVICES ==="
Get-PnpDevice -FriendlyName '*GPU*','*Display*','*Adreno*' -ErrorAction SilentlyContinue | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize

Write-Host "=== BACKLIGHT REGISTRY ==="
Get-ItemProperty -Path 'HKLM:\SOFTWARE\elish' -ErrorAction SilentlyContinue

Write-Host "=== POWER SCHEME SETTINGS ==="
powercfg /q | Select-String -Pattern "Subgroup.*(VIDEO|SUB_VIDEO)|Power Setting.*(VIDEOIDLE)|Current AC Power Setting Index|Current DC Power Setting Index" -Context 0,2
