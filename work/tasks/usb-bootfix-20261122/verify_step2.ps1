'===WIFI_LOG==='
Get-Content C:\Windows\elish-wifi.log -Tail 10
'===KEYS==='
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name FlushTLBOnEverySubmit | Select-Object FlushTLBOnEverySubmit
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler' -Name EnablePreemption | Select-Object EnablePreemption
'===GPU_DEVICE==='
Get-PnpDevice -Class Display | Select-Object FriendlyName, Status, Problem
