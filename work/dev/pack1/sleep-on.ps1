$ErrorActionPreference = 'Continue'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst'
New-ItemProperty $k -Name OneShot -Value 0 -PropertyType DWord -Force | Out-Null
$h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Services\elishsleepst'); $h.Flush(); $h.Close()
Write-VolumeCache -DriveLetter C
$p = Get-ItemProperty $k; "OneShot=$($p.OneShot) Guard=$($p.Guard)"
$e = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat; "Chg: ctl=$($e.ChgCtl) force=$($e.ChgIclForce) icl=$($e.ChgCtlIcl) type=$($e.ChgCtlType)"
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum {bootmgr} 2>&1' | Select-String 'bootsequence'
shutdown /r /t 3 /c "sleep stats poll"
'reboot issued'
