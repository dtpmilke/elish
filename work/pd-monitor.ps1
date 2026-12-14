Add-Type -AssemblyName System.Windows.Forms
$f='C:\elish\pd\monitor.log'
"start $(Get-Date -Format s)" | Set-Content $f
for($i=0;$i -lt 450;$i++){
  $b=Get-CimInstance Win32_Battery
  $ps=[System.Windows.Forms.SystemInformation]::PowerStatus
  $ws=Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus -ErrorAction SilentlyContinue | Select-Object -First 1
  $line = "{0} ac={1} bst={2} chg%={3} wmi_online={4} charging={5} rate={6} V={7}" -f (Get-Date -Format HH:mm:ss), $ps.PowerLineStatus, $b.BatteryStatus, $b.EstimatedChargeRemaining, $ws.PowerOnline, $ws.Charging, $ws.ChargeRate, $ws.Voltage
  Add-Content $f $line
  Start-Sleep 2
}
