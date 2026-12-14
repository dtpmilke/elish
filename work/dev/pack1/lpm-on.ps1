$ErrorActionPreference = 'Continue'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters'
$b = 'C:\elish\pkg\backup-lpm'; New-Item -ItemType Directory -Force $b | Out-Null
reg export 'HKLM\SYSTEM\CurrentControlSet\Services\qcpep\Parameters' "$b\qcpep-Parameters-before.reg" /y | Out-Null
$p = Get-ItemProperty $k; "before: EnableACPILPIPEP=$($p.EnableACPILPIPEP) DisableSystemLPM=$($p.DisableSystemLPM) EnableProcessorManagement=$($p.EnableProcessorManagement)"
New-ItemProperty $k -Name EnableACPILPIPEP -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name DisableSystemLPM -Value 0 -PropertyType DWord -Force | Out-Null
$h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Services\qcpep\Parameters'); $h.Flush(); $h.Close()
$p = Get-ItemProperty $k; "after: EnableACPILPIPEP=$($p.EnableACPILPIPEP) DisableSystemLPM=$($p.DisableSystemLPM) EnableProcessorManagement=$($p.EnableProcessorManagement)"
Write-VolumeCache -DriveLetter C
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
shutdown /r /t 3 /c "qcpep LPM on, kd"
'reboot issued'
