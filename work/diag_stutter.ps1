$report = [ordered]@{}

# 1. Flyout queries benchmark
$q = [ordered]@{}
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$bat = (Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue).EstimatedChargeRemaining
$sw.Stop()
$q['Battery_WMI_ms'] = $sw.ElapsedMilliseconds

$sw.Restart()
$brt = (Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue).CurrentBrightness
$sw.Stop()
$q['Brightness_WMI_ms'] = $sw.ElapsedMilliseconds

$sw.Restart()
$audio = (New-Object -ComObject MMDeviceEnumerator -ErrorAction SilentlyContinue)
$sw.Stop()
$q['Audio_COM_ms'] = $sw.ElapsedMilliseconds

$sw.Restart()
$bt = Get-PnpDevice -Class Bluetooth -Status OK -ErrorAction SilentlyContinue
$sw.Stop()
$q['Bluetooth_PnP_ms'] = $sw.ElapsedMilliseconds
$report['Flyout_Queries'] = $q

# 2. Power Plan & CPU frequency
$report['Active_Power_Scheme'] = (powercfg /getactivescheme)
$report['CPU_Clocks_MHz'] = (Get-CimInstance Win32_Processor | Select-Object -Property Name, CurrentClockSpeed, MaxClockSpeed)

# 3. Graphics Registry Settings
$gpuReg = [ordered]@{}
$dxkmd = Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -ErrorAction SilentlyContinue
if ($dxkmd) {
    $gpuReg['FlushTLBOnEverySubmit'] = $dxkmd.FlushTLBOnEverySubmit
    $gpuReg['EnableSysCacheForGpuhtw'] = $dxkmd.EnableSysCacheForGpuhtw
    $gpuReg['EnableSystemCache'] = $dxkmd.EnableSystemCache
}
$cl2 = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002' -ErrorAction SilentlyContinue
if ($cl2) {
    $gpuReg['Class0002_UBWCEnable'] = $cl2.UBWCEnable
}
$cl3 = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003' -ErrorAction SilentlyContinue
if ($cl3) {
    $gpuReg['Class0003_UBWCEnable'] = $cl3.UBWCEnable
}
$report['GPU_Registry'] = $gpuReg

# 4. Visual Effects & Animations
$vis = [ordered]@{}
$uiv = Get-ItemProperty 'HKCU:\Control Panel\Desktop' -ErrorAction SilentlyContinue
$vis['UserPreferencesMask'] = [System.BitConverter]::ToString($uiv.UserPreferencesMask)
$vis['MinAnimate'] = (Get-ItemProperty 'HKCU:\Control Panel\Desktop\WindowMetrics' -ErrorAction SilentlyContinue).MinAnimate
$vis['EnableTransparency'] = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -ErrorAction SilentlyContinue).EnableTransparency
$vis['TurnOffAnimations'] = (Get-ItemProperty 'HKCU:\Control Panel\Accessibility' -ErrorAction SilentlyContinue).DynamicScrollbars
$report['Visual_Effects'] = $vis

# 5. DWM / Process Performance
$procs = Get-Process -Name dwm, explorer, ShellHost, StartMenuExperienceHost, TextInputHost -ErrorAction SilentlyContinue | Select-Object Name, Id, CPU, WorkingSet64
$report['Key_Processes'] = $procs

$report | ConvertTo-Json -Depth 4 | Set-Content 'C:\elish\diag_stutter_result.json'
$report | ConvertTo-Json -Depth 4
