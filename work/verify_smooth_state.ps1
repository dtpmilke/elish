$res = [ordered]@{}

# 1. GPU Registry
$res['FlushTLBOnEverySubmit'] = (Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -ErrorAction SilentlyContinue).FlushTLBOnEverySubmit
$res['EnableSystemCache'] = (Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -ErrorAction SilentlyContinue).EnableSystemCache
$res['EnableSysCacheForGpuhtw'] = (Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -ErrorAction SilentlyContinue).EnableSysCacheForGpuhtw
$res['DxKMD_UBWCEnable'] = (Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -ErrorAction SilentlyContinue).UBWCEnable
$res['Class0002_UBWCEnable'] = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002' -ErrorAction SilentlyContinue).UBWCEnable

# 2. MenuShowDelay & Search
$res['MenuShowDelay'] = (Get-ItemProperty 'HKCU:\Control Panel\Desktop' -ErrorAction SilentlyContinue).MenuShowDelay
$res['BingSearchEnabled'] = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Search' -ErrorAction SilentlyContinue).BingSearchEnabled
$res['DisableWebSearch'] = (Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search' -ErrorAction SilentlyContinue).DisableWebSearch

# 3. CPU and DWM
$res['DWM_Running'] = (Get-Process dwm -ErrorAction SilentlyContinue).Responding
$res['Explorer_Running'] = (Get-Process explorer -ErrorAction SilentlyContinue).Responding

$res | ConvertTo-Json
