$b = Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus -ErrorAction SilentlyContinue
$f = Get-CimInstance -Namespace root\wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue
'{0:s} remaining={1} full={2} charging={3} discharging={4} ac={5}' -f (Get-Date), $b.RemainingCapacity, $f.FullChargedCapacity, $b.Charging, $b.Discharging, $b.PowerOnline
cmd /c 'bcdedit /enum {current}' | Select-String 'debug'
