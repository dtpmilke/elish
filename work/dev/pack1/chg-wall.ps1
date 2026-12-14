$ErrorActionPreference = 'Continue'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat'
New-ItemProperty $k -Name ChgIclForce -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ChgDump -Value 1 -PropertyType DWord -Force | Out-Null
$h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Services\elishbat'); $h.Flush(); $h.Close()
Write-VolumeCache -DriveLetter C
$p = Get-ItemProperty $k; "ChgCtl=$($p.ChgCtl) ChgTempCtl=$($p.ChgTempCtl) ChgIclForce=$($p.ChgIclForce) ChgDump=$($p.ChgDump) Guard=$($p.Guard)"
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum {bootmgr} 2>&1' | Select-String 'bootsequence|default'
shutdown /r /t 3 /c "chg wall test"
'reboot issued'
