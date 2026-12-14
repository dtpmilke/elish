$ErrorActionPreference = 'Continue'
$null = cmd /c 'schtasks /delete /tn elishsleepst_setup /f 2>&1'
'task left: ' + [bool](Get-ScheduledTask -TaskName elishsleepst_setup -ErrorAction SilentlyContinue)
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ROOT\ELISHSLEEPST\0000' | Select-Object HardwareID,Service | Format-List | Out-String
foreach ($k in 'SYSTEM\CurrentControlSet\Services\elishsleepst','SYSTEM\CurrentControlSet\Enum\ROOT\ELISHSLEEPST\0000','SYSTEM\CurrentControlSet\Control\Class\{4D36E97D-E325-11CE-BFC1-08002BE10318}\9001') { try { $h=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($k); if($h){$h.Flush();$h.Close()} } catch { "flush $k : $_" } }
Write-VolumeCache -DriveLetter C
$j = Get-Content (Get-ChildItem C:\elish\pkg\backup -Directory | Sort-Object Name | Select-Object -Last 1).FullName\state.json -Raw -ErrorAction SilentlyContinue
'newservices in state: ' + (($j | ConvertFrom-Json).newservices -join ',')
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat; "elishbat ChgCtl=$($p.ChgCtl) ChgTempCtl=$($p.ChgTempCtl) ChgIclForce=$($p.ChgIclForce) Guard=$($p.Guard)"
(Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens).ThermCtl
(Get-WmiObject Win32_Battery).EstimatedChargeRemaining
