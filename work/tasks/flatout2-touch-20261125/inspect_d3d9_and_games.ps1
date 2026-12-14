$ErrorActionPreference = 'Continue'
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue

Write-Output "=== SysWOW64 d3d9* & d3d12* ==="
Get-Item 'C:\Windows\SysWOW64\d3d9*.dll','C:\Windows\SysWOW64\d3d12*.dll','C:\Windows\SysWOW64\d3d11*.dll','C:\Windows\SysWOW64\vulkan*.dll' -ErrorAction SilentlyContinue | Select-Object Name, Length, @{N='Ver';E={$_.VersionInfo.FileVersion}}, @{N='Desc';E={$_.VersionInfo.FileDescription}} | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== dgVoodoo2 MS folders ==="
Get-ChildItem 'C:\Games\dgVoodoo2\MS' -Recurse -File -ErrorAction SilentlyContinue | Select-Object FullName, Length | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== Other working games (GTAVC, AssaultCube) ==="
Get-ChildItem 'C:\Games\GTAVC','C:\Games\AssaultCube' -Recurse -Depth 2 -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in '.dll','.ini','.conf','.cfg','.cmd','.bat' } | Select-Object FullName, Length | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== Qualcomm GPU driver files / registry ==="
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\*' -ErrorAction SilentlyContinue | Out-String | Write-Output
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Direct3D*' -ErrorAction SilentlyContinue | Out-String | Write-Output
