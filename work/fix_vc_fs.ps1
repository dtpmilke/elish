$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

# Switch dgVoodoo.conf back to FullScreenMode = true (fake fullscreen = borderless DXGI), 1280x800, FastVideoMemoryAccess=false
$confPath = "$vcDir\dgVoodoo.conf"
$c = Get-Content $confPath -Raw
$c = $c -replace '(?m)^FullScreenMode\s*=\s*false', 'FullScreenMode                      = true'
[IO.File]::WriteAllText($confPath, $c, [Text.Encoding]::ASCII)
Write-Host "Set FullScreenMode = true in dgVoodoo.conf (with movies_bak skipped, 1280x800, FastVideoMemoryAccess=false)"

# Launch gta-vc.exe directly
$act = New-ScheduledTaskAction -Execute "$vcDir\gta-vc.exe" -WorkingDirectory $vcDir
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 6

$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue | Select-Object -First 1
if ($p) {
    Write-Host "GTA ALIVE! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)' Resp=$($p.Responding)"
} else {
    Write-Host "GTA NOT RUNNING!"
}

# Capture screenshot
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
for ($i = 0; $i -lt 12; $i++) { Start-Sleep 1; if ((Get-ScheduledTask -TaskName 'cap_live').State -eq 'Ready') { break } }
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item C:\elish\vc_live.png -EA SilentlyContinue
Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
