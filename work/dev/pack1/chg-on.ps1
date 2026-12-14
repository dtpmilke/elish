$ErrorActionPreference = 'Continue'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat'
New-ItemProperty $k -Name ChgTempCtl -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ChgIclForce -Value 0x10 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ChgCtl -Value 1 -PropertyType DWord -Force | Out-Null
$h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Services\elishbat'); $h.Flush(); $h.Close()
Write-VolumeCache -DriveLetter C
$p = Get-ItemProperty $k; "ChgCtl=$($p.ChgCtl) ChgTempCtl=$($p.ChgTempCtl) ChgIclForce=$($p.ChgIclForce) Guard=$($p.Guard)"
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
shutdown /r /t 3 /c "chg-ctl6 ChgCtl=1"
'reboot issued'
