'=== 1. POWER & DPC/CPU ==='
powercfg /getactivescheme
$r = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings' -EA SilentlyContinue
"ThermState=$($r.ThermState) ThermCap=$($r.ThermCap) Tmax=$([math]::Round($r.ThermTmax/1000,1))C GPU0=$([math]::Round($r.'gpuss-0'/1000,1))C Prime=$([math]::Round($r.'cpu-1-7'/1000,1))C"
'=== 2. GPU & DXGKRNL EVENTS ==='
$bt = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$bt} -EA SilentlyContinue | Where-Object { $_.Level -le 3 -and $_.ProviderName -notmatch 'DistributedCOM' } | Select-Object -First 15 TimeCreated, Id, LevelDisplayName, ProviderName | Format-Table -AutoSize
'=== 3. KEY HARDWARE (Audio, BT, Touch, Battery, Sensors) ==='
Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in @('MEDIA','AudioEndpoint','Bluetooth','Battery','Sensor','HIDClass') } | Select-Object Class, Status, Problem, FriendlyName | Sort-Object Class | Format-Table -AutoSize
'=== 4. BATTERY ==='
Get-CimInstance Win32_Battery -EA SilentlyContinue | Select-Object Name, EstimatedChargeRemaining, BatteryStatus | Format-Table -AutoSize
