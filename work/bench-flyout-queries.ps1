$results = [ordered]@{}

# 1. Battery query
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$bat = (Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue).EstimatedChargeRemaining
$sw.Stop()
$results['Battery (WMI Win32_Battery)'] = "$($sw.ElapsedMilliseconds) ms (val=$bat)"

# 2. Brightness query
$sw.Restart()
$brt = (Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue).CurrentBrightness
$sw.Stop()
$results['Brightness (WmiMonitorBrightness)'] = "$($sw.ElapsedMilliseconds) ms (val=$brt)"

# 3. Audio query
$sw.Restart()
$audio = (New-Object -ComObject MMDeviceEnumerator -ErrorAction SilentlyContinue)
$sw.Stop()
$results['Audio (MMDeviceEnumerator COM create)'] = "$($sw.ElapsedMilliseconds) ms"

# 4. Wi-Fi show networks
$sw.Restart()
$wlan = netsh wlan show networks 2>&1
$sw.Stop()
$results['Wi-Fi (netsh wlan show networks)'] = "$($sw.ElapsedMilliseconds) ms"

# 5. Bluetooth query
$sw.Restart()
$bt = Get-PnpDevice -Class Bluetooth -Status OK -ErrorAction SilentlyContinue
$sw.Stop()
$results['Bluetooth (PnP query)'] = "$($sw.ElapsedMilliseconds) ms"

$results | Format-Table -AutoSize @{Label='Component'; Expression={$_.Key}}, @{Label='Duration'; Expression={$_.Value}}
