$ErrorActionPreference = 'Continue'
foreach ($i in 1..3) {
  $c = Get-Counter '\Processor Information(_Total)\Processor Frequency','\Processor Information(_Total)\% of Maximum Frequency','\Processor Information(_Total)\% Processor Utility' -ErrorAction SilentlyContinue
  ($c.CounterSamples | ForEach-Object { '{0}={1:N0}' -f ($_.Path -replace '.*\',''), $_.CookedValue }) -join '  '
  Start-Sleep 2
}
$r = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings
"Tmax=$($r.ThermTmax) Cap=$($r.ThermCap) State=0x$('{0:X}' -f $r.ThermState) Overrides=$($r.ThermOverrides)"
Get-CimInstance Win32_Processor | Select-Object -First 8 Name,CurrentClockSpeed,MaxClockSpeed | Format-Table -AutoSize | Out-String
