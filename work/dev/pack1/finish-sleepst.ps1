$ErrorActionPreference = 'Continue'
$done = "$env:SystemRoot\Temp\elishsleepst_system.done"
Remove-Item $done -ErrorAction SilentlyContinue
Copy-Item C:\elish\pkg\elishsleepst_system.cmd "$env:SystemRoot\Temp\elishsleepst_system.cmd" -Force
$null = cmd /c 'schtasks /run /tn elishsleepst_setup 2>&1'
$t0 = Get-Date; while (-not (Test-Path $done) -and ((Get-Date) - $t0).TotalSeconds -lt 30) { Start-Sleep -Milliseconds 500 }
$null = cmd /c 'schtasks /delete /tn elishsleepst_setup /f 2>&1'
'done exists: ' + (Test-Path $done)
if (Test-Path $done) { Get-Content $done }
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst | Select-Object Type,Start,ErrorControl,ImagePath,Guard,OneShot | Format-List | Out-String
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ROOT\ELISHSLEEPST\0000' -ErrorAction SilentlyContinue | Select-Object HardwareID,Service | Format-List | Out-String
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters' | Select-Object DspLife,DspMask | Format-List | Out-String
foreach ($k in 'SYSTEM\CurrentControlSet\Services\elishsleepst','SYSTEM\CurrentControlSet\Services\elishbat','SYSTEM\CurrentControlSet\Services\elishtsens','SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters') { try { $h=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($k); if($h){$h.Flush();$h.Close()} } catch { "flush $k : $_" } }
Write-VolumeCache -DriveLetter C
'flushed'
Get-ScheduledTask -TaskName elishsleepst_setup -ErrorAction SilentlyContinue | Select-Object TaskName | Out-String
