$ErrorActionPreference = 'Continue'
$src = 'C:\elish\nt'
Copy-Item "$src\elishnt.sys" "$env:SystemRoot\System32\drivers\elishnt.sys" -Force
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishnt'
New-Item $k -Force | Out-Null
New-ItemProperty $k -Name Type -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name Start -Value 3 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ErrorControl -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ImagePath -Value '\SystemRoot\System32\drivers\elishnt.sys' -PropertyType ExpandString -Force | Out-Null
New-ItemProperty $k -Name DisplayName -Value 'elish PPM/deep-sleep observer (read-only)' -PropertyType String -Force | Out-Null
New-Item "$k\Parameters" -Force | Out-Null
New-ItemProperty "$k\Parameters" -Name Guard -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty "$k\Parameters" -Name IntervalMs -Value 500 -PropertyType DWord -Force | Out-Null
Remove-Item "$env:SystemRoot\elishnt.log" -ErrorAction SilentlyContinue
Copy-Item "$src\elishnt_system.cmd" "$env:SystemRoot\Temp\elishnt_system.cmd" -Force
Remove-Item "$env:SystemRoot\Temp\elishnt_system.done" -ErrorAction SilentlyContinue
$cmd = "$env:SystemRoot\Temp\elishnt_system.cmd"
$null = cmd /c "schtasks /create /tn elishnt_setup /ru SYSTEM /sc once /st 23:59 /tr ""\""$cmd\"" install"" /f 2>&1"
$null = cmd /c "schtasks /run /tn elishnt_setup 2>&1"
$t0 = Get-Date; while (-not (Test-Path "$env:SystemRoot\Temp\elishnt_system.done") -and ((Get-Date) - $t0).TotalSeconds -lt 40) { Start-Sleep -Milliseconds 500 }
$null = cmd /c "schtasks /delete /tn elishnt_setup /f 2>&1"
if (Test-Path "$env:SystemRoot\Temp\elishnt_system.done") { 'done: ' + ((Get-Content "$env:SystemRoot\Temp\elishnt_system.done") -join ' | ') } else { 'ВНИМАНИЕ: .done не появился' }
(Get-FileHash "$env:SystemRoot\System32\drivers\elishnt.sys" -Algorithm SHA1).Hash
Get-ItemProperty "$k\Parameters" | Select-Object Guard,IntervalMs | Out-String
