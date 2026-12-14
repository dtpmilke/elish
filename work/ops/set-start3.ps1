$ErrorActionPreference = 'Stop'
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
function L($s){ Write-Output $s }

L "=== SET-START3 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
$q = Get-ItemProperty -Path $svcPath
L ("QCDX Start before = " + $q.Start)

Set-ItemProperty -Path $svcPath -Name "Start" -Value 3 -Type DWord

$q2 = Get-ItemProperty -Path $svcPath
L ("QCDX Start after  = " + $q2.Start)
if ($q2.Start -ne 3) { L "FATAL: Start != 3"; exit 2 }

# flush volume cache (file-level), then give the ConfigManager lazy writer a beat to flush the SYSTEM hive
try { Write-VolumeCache -DriveLetter C | Out-Null; L "Write-VolumeCache C ok" } catch { L ("flush warn: " + $_.Exception.Message) }
try { Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue | Out-Null } catch {}
Start-Sleep -Seconds 5

$q3 = Get-ItemProperty -Path $svcPath
L ("QCDX Start verify = " + $q3.Start)
if ($q3.Start -ne 3) { L "FATAL: verify Start != 3"; exit 2 }

L "=== SET-START3 OK ==="
