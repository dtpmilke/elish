$res = [ordered]@{}

# 1. Measure individual components of Quick Settings with precision
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$bat = (Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue)
$sw.Stop()
$res['1_Battery_WMI_ms'] = $sw.ElapsedMilliseconds
$res['Battery_Device'] = $bat.DeviceID

$sw.Restart()
$brt = (Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue)
$sw.Stop()
$res['2_Brightness_WMI_ms'] = $sw.ElapsedMilliseconds
$res['Brightness_Val'] = $brt.CurrentBrightness

$sw.Restart()
$bt = Get-PnpDevice -Class Bluetooth -Status OK -ErrorAction SilentlyContinue
$sw.Stop()
$res['3_Bluetooth_PnP_ms'] = $sw.ElapsedMilliseconds
$res['Bluetooth_Devices_Count'] = @($bt).Count

$sw.Restart()
$wlan = netsh wlan show interfaces 2>&1
$sw.Stop()
$res['4_Wlan_Interfaces_ms'] = $sw.ElapsedMilliseconds

$sw.Restart()
$wlanScan = netsh wlan show networks 2>&1
$sw.Stop()
$res['5_Wlan_Show_Networks_ms'] = $sw.ElapsedMilliseconds

# 2. Check running shell host processes for Quick Settings
$res['ShellProcesses'] = Get-Process ShellHost, ShellExperienceHost, explorer -ErrorAction SilentlyContinue | Select-Object Name, Id, WS_MB, Threads, CPU

# 3. Check Battery and Brightness services
$res['BatteryDriver'] = Get-WmiObject Win32_PnPSignedDriver | Where-Object { $_.DeviceClass -match 'Battery' } | Select-Object DeviceName, Manufacturer, DriverVersion
$res['BrightnessTask'] = Get-ScheduledTask -TaskName '*brightness*' -ErrorAction SilentlyContinue | Select-Object TaskName, State

$res | ConvertTo-Json -Depth 4
