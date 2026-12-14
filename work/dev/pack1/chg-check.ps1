$ErrorActionPreference = 'Continue'
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat
($p.PSObject.Properties | Where-Object { $_.Name -match '^(Chg|Guard)' } | ForEach-Object { '{0}={1}' -f $_.Name, $_.Value }) -join '  '
'--- SMB5 regs:'
($p.PSObject.Properties | Where-Object { $_.Name -match '^ChgR_' } | Sort-Object Name | ForEach-Object { '{0}=0x{1:X}' -f $_.Name, $_.Value }) -join '  '
Get-WmiObject -Namespace root\wmi -Class BatteryStatus -ErrorAction SilentlyContinue | Select-Object Charging,Discharging,ChargeRate,DischargeRate,RemainingCapacity,Voltage | Format-List | Out-String
Get-WmiObject Win32_Battery | Select-Object EstimatedChargeRemaining,BatteryStatus | Format-List | Out-String
Get-Service elishbat,elishtsens,elishwav | Format-Table Name,Status -AutoSize | Out-String
