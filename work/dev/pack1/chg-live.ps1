$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat
(Get-Date -Format T) + ' ' + ((($p.PSObject.Properties | Where-Object { $_.Name -match '^(ChgCtl|ChgTemp|ChgRead|ChgPet|ChgEn|Guard)' } | ForEach-Object { '{0}={1}' -f $_.Name, $_.Value })) -join ' ')
$b = Get-WmiObject Win32_Battery; "pct=$($b.EstimatedChargeRemaining) status=$($b.BatteryStatus)"
