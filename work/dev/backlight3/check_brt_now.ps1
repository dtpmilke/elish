$ErrorActionPreference = 'Continue'
Write-Host "=== Process ==="
Get-Process ElishBrightnessSync -EA SilentlyContinue | Select-Object Id, ProcessName, StartTime
Write-Host "=== WMI ==="
Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Select-Object CurrentBrightness, Levels
Write-Host "=== Reg HKLM\SOFTWARE\elish ==="
Get-ItemProperty -Path HKLM:\SOFTWARE\elish -EA SilentlyContinue | Select-Object Brightness
Write-Host "=== brightness-sync.log ==="
Get-Content C:\elish\brightness-sync.log -Tail 20 -EA SilentlyContinue
Write-Host "=== elishbl.log ==="
Get-Content C:\Windows\elishbl.log -Tail 15 -EA SilentlyContinue
