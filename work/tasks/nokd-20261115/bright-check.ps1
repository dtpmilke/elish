# bright-check.ps1 — только чтение: (1) явный SleepMode в реестре; (2) интерфейс яркости Windows (WMI) и мониторы.
# Запуск до и после gpu-arm: powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\bright-check.ps1
$ErrorActionPreference = 'Continue'
"== time " + (Get-Date -Format 'HH:mm:ss') + "  uptime " + [int]((Get-Date)-(Get-CimInstance Win32_OperatingSystem).LastBootUpTime).TotalSeconds + " s"
"== registry: SleepMode / A6x (HKLM\SOFTWARE\QCOM, display class key)"
foreach ($root in 'HKLM:\SOFTWARE\QCOM', 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}') {
  if (Test-Path $root) {
    Get-ChildItem $root -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
      $k = $_
      if ($k.PSChildName -eq 'A6x') { "KEY A6x: " + $k.Name }
      foreach ($v in $k.GetValueNames()) { if ($v -match 'SleepMode|Ifpc|IFPC') { "VAL " + $k.Name + " : " + $v + " = " + $k.GetValue($v) } }
    }
  } else { "no " + $root }
}
"== GPU"
Get-PnpDevice -Class Display -PresentOnly | Format-Table -AutoSize Status, Problem, FriendlyName
"== monitors (PnP)"
Get-PnpDevice -Class Monitor -PresentOnly -ErrorAction SilentlyContinue | Format-Table -AutoSize Status, Problem, InstanceId, FriendlyName
"== WmiMonitorBrightness"
try { Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -ErrorAction Stop | Format-List InstanceName, Active, CurrentBrightness, Levels } catch { "none: " + $_.Exception.Message }
"== WmiMonitorBrightnessMethods"
try { Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightnessMethods -ErrorAction Stop | Format-List InstanceName, Active } catch { "none: " + $_.Exception.Message }
"== elishbl"
(Get-Service elishbl -ErrorAction SilentlyContinue).Status
"Brightness reg = " + (Get-ItemProperty HKLM:\SOFTWARE\elish -ErrorAction SilentlyContinue).Brightness
