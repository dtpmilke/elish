(Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat | Select-Object ChgCtl,Guard,ChgTempCtl | Format-List | Out-String
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishwav | Select-Object ImagePath | Format-List | Out-String
Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters'
Get-FileHash C:\Windows\System32\drivers\elishbat.sys,C:\Windows\System32\drivers\elishpcie.sys -Algorithm SHA1 | Select-Object Hash,Path | Format-Table -AutoSize | Out-String
(Get-WmiObject Win32_Battery | Select-Object EstimatedChargeRemaining,BatteryStatus | Format-List | Out-String)
Test-Path C:\elish\pkg
