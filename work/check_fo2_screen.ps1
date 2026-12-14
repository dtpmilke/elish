$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Write-Host "=== FlatOut2 Process ==="
Get-Process -Name '*flatout*' -EA SilentlyContinue | Format-Table Id, CPU, @{N='RAM_MB';E={[math]::Round($_.WorkingSet64/1MB)}}, MainWindowTitle, Responding -AutoSize

Write-Host "=== device.cfg ==="
$cfgFile = "C:\Games\FlatOut 2\Savegame\device.cfg"
if (Test-Path $cfgFile) { Get-Content $cfgFile } else { Write-Host "No device.cfg yet" }

Remove-Item C:\elish\vc_live.png -EA SilentlyContinue
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
for ($i = 0; $i -lt 12; $i++) { Start-Sleep 1; if ((Get-ScheduledTask -TaskName 'cap_live').State -eq 'Ready') { break } }
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item C:\elish\vc_live.png -EA SilentlyContinue
Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
