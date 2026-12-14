$res = @{}
$res['Class_0000'] = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0000' -EA SilentlyContinue | Select-Object UBWCEnable, EnableSystemCache, EnableSysCacheForGpuhtw, DriverDesc, MatchingDeviceId, DisableDCVS, PreventPowerCollapse, ForceSeamlessBootTransition
$res['DxKMD'] = Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -EA SilentlyContinue | Select-Object UBWCEnable, DDRHighestBankBit, GmemSize, PreventPowerCollapse
$res['DxKMD_GRAPHICS'] = Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -EA SilentlyContinue | Select-Object EnableSystemCache, EnableSysCacheForGpuhtw, FlushTLBOnEverySubmit
$res['DxKMD_FREQ'] = Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL' -EA SilentlyContinue | Select-Object MaxClampPstate
$res['GraphicsDrivers'] = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' -EA SilentlyContinue | Select-Object TdrLevel, DxgKrnlVersion, HwSchMode
$res | ConvertTo-Json -Depth 3 | Set-Content 'C:\elish\cur_reg.json'
