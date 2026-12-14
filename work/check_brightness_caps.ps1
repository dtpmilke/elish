$ErrorActionPreference = 'Continue'
Write-Host "=== Device Interfaces ==="
$b1 = Get-CimInstance -ClassName Win32_PnPEntity | Where-Object { $_.PNPClass -eq 'Monitor' }
$b1 | Format-Table DeviceID, Name, Status

Write-Host "=== Monitor Device Interfaces from Registry ==="
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses\{FDE5BBA4-B3F9-46FB-BDAA-0728CE3100B4}' -EA SilentlyContinue | Select-Object PSChildName
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses\{148a3c98-0ecd-465a-b634-b05f195f7739}' -EA SilentlyContinue | Select-Object PSChildName

Write-Host "=== WMI Brightness Classes ==="
Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Format-List Active, CurrentBrightness, InstanceName, Levels
Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorConnectionParams -EA SilentlyContinue | Format-List Active, InstanceName, VideoOutputTechnology

Write-Host "=== Display Registry Config ==="
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e96e-e325-11ce-bfc1-08002be10318}\0005' -EA SilentlyContinue | Select-Object DriverDesc, ProviderName
