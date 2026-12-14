$ErrorActionPreference='Continue'
Write-Host 'FILES:'
Get-ChildItem 'C:\Users','C:\ProgramData','C:\' -Filter 'ext4.vhdx' -Recurse -Force -File -ErrorAction SilentlyContinue |
  Select-Object FullName,Length,CreationTime,LastWriteTime
Write-Host 'WSL:'
wsl.exe --status
wsl.exe --list --verbose
Write-Host 'PROCESSES:'
Get-Process -Name 'wsl','wslhost','Vmmem*','vmcompute' -ErrorAction SilentlyContinue |
  Select-Object Id,Name,CPU,StartTime,Path
