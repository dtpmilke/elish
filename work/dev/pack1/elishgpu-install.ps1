$ErrorActionPreference = 'Continue'
$src = 'C:\elish\gpu'
Copy-Item "$src\elishgpu.sys" "$env:SystemRoot\System32\drivers\elishgpu.sys" -Force
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishgpu'
New-Item $k -Force | Out-Null
New-ItemProperty $k -Name Type -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name Start -Value 3 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ErrorControl -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name ImagePath -Value '\SystemRoot\System32\drivers\elishgpu.sys' -PropertyType ExpandString -Force | Out-Null
New-ItemProperty $k -Name DisplayName -Value 'elish GPU MMIO observer (read-only, gated)' -PropertyType String -Force | Out-Null
New-ItemProperty $k -Name OneShot -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name Snap -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name StageB -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name StageC -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty $k -Name Guard -Value 0 -PropertyType DWord -Force | Out-Null
Remove-Item "$env:SystemRoot\elishgpu.log" -ErrorAction SilentlyContinue
Copy-Item "$src\elishgpu_system.cmd" "$env:SystemRoot\Temp\elishgpu_system.cmd" -Force
Remove-Item "$env:SystemRoot\Temp\elishgpu_system.done" -ErrorAction SilentlyContinue
$cmd = "$env:SystemRoot\Temp\elishgpu_system.cmd"
$null = cmd /c "schtasks /create /tn elishgpu_setup /ru SYSTEM /sc once /st 23:59 /tr ""\""$cmd\"" install"" /f 2>&1"
$null = cmd /c "schtasks /run /tn elishgpu_setup 2>&1"
$t0 = Get-Date; while (-not (Test-Path "$env:SystemRoot\Temp\elishgpu_system.done") -and ((Get-Date) - $t0).TotalSeconds -lt 40) { Start-Sleep -Milliseconds 500 }
$null = cmd /c "schtasks /delete /tn elishgpu_setup /f 2>&1"
if (Test-Path "$env:SystemRoot\Temp\elishgpu_system.done") { 'done: ' + ((Get-Content "$env:SystemRoot\Temp\elishgpu_system.done") -join ' | ') } else { 'ВНИМАНИЕ: .done не появился' }
(Get-FileHash "$env:SystemRoot\System32\drivers\elishgpu.sys" -Algorithm SHA1).Hash
Get-ItemProperty $k | Select-Object Guard,StageB,StageC,OneShot | Out-String
