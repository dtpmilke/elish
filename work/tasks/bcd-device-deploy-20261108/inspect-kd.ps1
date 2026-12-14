$ErrorActionPreference='Stop'
Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(kd|windbg|powershell)\.exe$' -and ($_.Name -ne 'powershell.exe' -or $_.CommandLine -match 'kdwrap') } | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Depth 3
$package=Get-AppxPackage Microsoft.WinDbg
if ($package) { Join-Path $package.InstallLocation 'amd64\kd.exe' }
Get-Item 'C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\kd.exe' -ErrorAction SilentlyContinue | Select-Object FullName
Get-NetUDPEndpoint -LocalPort 50005 -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,OwningProcess
Get-Item C:\kd\out.log,C:\kd\in.txt,C:\kd\break -ErrorAction SilentlyContinue | Select-Object FullName,Length,LastWriteTime
