$b = Get-WmiObject Win32_Battery
$s = Get-WmiObject -Namespace root\wmi -Class BatteryStatus -ErrorAction SilentlyContinue
$c = Get-WmiObject -Namespace root\wmi -Class BatteryStatus -ErrorAction SilentlyContinue | Select-Object -First 1
(Get-Date -Format T) + ' pct=' + $b.EstimatedChargeRemaining + ' status=' + $b.BatteryStatus + ' rate=' + $c.ChargeRate + '/' + $c.DischargeRate + ' cap=' + $c.RemainingCapacity + ' V=' + $c.Voltage + ' charging=' + $c.Charging
