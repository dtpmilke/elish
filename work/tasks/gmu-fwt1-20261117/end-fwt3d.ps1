$ErrorActionPreference = 'Stop'
$root = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
if ((Get-ItemProperty $root).Start -ne 4) { throw 'QCDX auto start is not disabled' }
if (Test-Path "$root\StartOverride") { throw 'Unexpected StartOverride' }
$key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Services\QCDX', $true)
try { $key.Flush() } finally { $key.Close() }
Write-VolumeCache -DriveLetter C | Out-Null
'START4_FLUSH_OK_SHUTDOWN_REQUEST'
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw "shutdown failed $LASTEXITCODE" }
'SHUTDOWN_SCHEDULED'
