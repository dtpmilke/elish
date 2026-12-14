# diag-display.ps1 - READ-ONLY: monitors, display topology (via dispcfg task), display idle timeout, power source,
# recent display/power events, qcdx package file versions. No changes on the tablet except appending to C:\elish\gpu\dispcfg.log.
$ErrorActionPreference = 'Continue'
"== time " + (Get-Date -Format 'HH:mm:ss')
"== display adapters (present)"
Get-PnpDevice -Class Display -PresentOnly -EA SilentlyContinue | ForEach-Object { "{0} | {1} | {2} | {3}" -f $_.Status, $_.Problem, $_.FriendlyName, $_.InstanceId }
"== monitors (present)"
Get-PnpDevice -Class Monitor -PresentOnly -EA SilentlyContinue | ForEach-Object { "{0} | {1} | {2} | {3}" -f $_.Status, $_.Problem, $_.FriendlyName, $_.InstanceId }
"== power source"
try { Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus -EA Stop | ForEach-Object { "PowerOnline=" + $_.PowerOnline + " Charging=" + $_.Charging + " Discharging=" + $_.Discharging } } catch { "BatteryStatus: " + $_.Exception.Message }
"== display idle timeout (VIDEOIDLE), console lock display off, adaptive"
cmd /c "powercfg /query SCHEME_CURRENT SUB_VIDEO VIDEOIDLE 2>&1" | Select-String '0x'
cmd /c "powercfg /query SCHEME_CURRENT SUB_VIDEO VIDEOCONLOCK 2>&1" | Select-String '0x'
"== events (System, last 15 min): display / power"
Get-WinEvent -FilterHashtable @{LogName = 'System'; StartTime = (Get-Date).AddMinutes(-15) } -EA SilentlyContinue |
  Where-Object { $_.ProviderName -match 'Display|dxgkrnl|Dxg|Kernel-Power|Monitor|Win32k' -or $_.Id -in 4101, 4116 } |
  Select-Object -First 20 | ForEach-Object { "{0} id={1} {2}" -f $_.TimeCreated.ToString('HH:mm:ss'), $_.Id, $_.ProviderName }
"== dispcfg task"
if ((Test-Path C:\elish\gpu\dispcfg.ps1) -and (Test-Path C:\elish\gpu\dispcfgtask.ps1)) {
  $before = 0; if (Test-Path C:\elish\gpu\dispcfg.log) { $before = (Get-Content C:\elish\gpu\dispcfg.log).Count }
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\dispcfgtask.ps1
  $n = 0
  for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 2
    if (Test-Path C:\elish\gpu\dispcfg.log) { $n = (Get-Content C:\elish\gpu\dispcfg.log).Count; if ($n -gt $before + 3) { Start-Sleep -Seconds 2; break } }
  }
  if (Test-Path C:\elish\gpu\dispcfg.log) { Get-Content C:\elish\gpu\dispcfg.log | Select-Object -Skip $before } else { "no dispcfg.log" }
} else { "dispcfg scripts absent in C:\elish\gpu" }
"== qcdx package files"
$d = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
Get-ChildItem $d -File -EA SilentlyContinue | Sort-Object Name | ForEach-Object { "{0,-44} {1,9} {2,-22} {3}" -f $_.Name, $_.Length, $_.VersionInfo.FileVersion, $_.LastWriteTime.ToString('yyyy-MM-dd HH:mm') }
"== done " + (Get-Date -Format 'HH:mm:ss')
