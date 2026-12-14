$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Write-Host "=== GTA Process ==="
Get-Process -Name 'gta-vc' -EA SilentlyContinue | Format-Table Id, CPU, @{N='RAM_MB';E={[math]::Round($_.WorkingSet64/1MB)}}, MainWindowTitle, Responding -AutoSize

Write-Host "=== User Files ==="
Get-ChildItem "C:\Users\user\Documents\GTA Vice City User Files" -EA SilentlyContinue | Format-Table Name, Length, LastWriteTime -AutoSize

# Run cap_live and wait for Ready
Remove-Item C:\elish\vc_live.png -EA SilentlyContinue
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 1
    if ((Get-ScheduledTask -TaskName 'cap_live').State -eq 'Ready') { break }
}
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item C:\elish\vc_live.png -EA SilentlyContinue
Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
