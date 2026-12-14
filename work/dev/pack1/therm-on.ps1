$ErrorActionPreference = 'Continue'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services'
'before: elishepss Start=' + (Get-ItemProperty "$svc\elishepss").Start + ' ThermCtl=' + (Get-ItemProperty "$svc\elishtsens").ThermCtl
New-ItemProperty "$svc\elishepss" -Name Start -Value 4 -PropertyType DWord -Force | Out-Null
New-ItemProperty "$svc\elishtsens" -Name ThermCtl -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty "$svc\elishbat" -Name ChgIclForce -Value 0x10 -PropertyType DWord -Force | Out-Null
New-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters' -Name DspLife -Value 1 -PropertyType DWord -Force | Out-Null
foreach ($k in 'SYSTEM\CurrentControlSet\Services\elishepss','SYSTEM\CurrentControlSet\Services\elishtsens','SYSTEM\CurrentControlSet\Services\elishbat','SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters') { $h=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($k); $h.Flush(); $h.Close() }
Write-VolumeCache -DriveLetter C
'after: elishepss Start=' + (Get-ItemProperty "$svc\elishepss").Start + ' ThermCtl=' + (Get-ItemProperty "$svc\elishtsens").ThermCtl + ' ChgIclForce=' + (Get-ItemProperty "$svc\elishbat").ChgIclForce + ' DspLife=' + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters').DspLife
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
shutdown /r /t 3 /c "therm+dsplife kd"
'reboot issued'
