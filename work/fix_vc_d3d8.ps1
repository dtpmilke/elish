$vcDir = "C:\Games\GTAVC\GTA Vice City"
$wsZip = "C:\Games\GTAVC.WidescreenFix.zip"

taskkill /F /IM gta-vc.exe 2>$null

# Re-extract d3d8.dll from WidescreenFix.zip
& "C:\Program Files\7-Zip\7z.exe" x $wsZip "-o$vcDir" -y | Out-Null
Write-Host "Extracted ThirteenAG d3d8.dll, size: $((Get-Item "$vcDir\d3d8.dll").Length) bytes"

# Dismiss any previous window
$taskCmd = 'powershell.exe -ExecutionPolicy Bypass -File C:\elish\enum_windows.ps1 > C:\elish\enum_out.txt 2>&1'
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c $taskCmd"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'enum_win' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'enum_win'
Start-Sleep -Seconds 2
Unregister-ScheduledTask -TaskName 'enum_win' -Confirm:$false -ErrorAction SilentlyContinue 2>$null

# Launch GTA VC
Write-Host "Launching GTA VC with ThirteenAG d3d8.dll wrapper..."
$act2 = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
Register-ScheduledTask -TaskName 'run_vc' -Action $act2 -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'

Start-Sleep -Seconds 8

$proc = Get-Process | Where-Object { $_.ProcessName -like '*gta*' }
if ($proc) {
    Write-Host "GTA Process running: PID $($proc.Id), RAM: $([math]::Round($proc.WorkingSet64/1MB)) MB"
} else {
    Write-Host "GTA process not found"
}

# Capture screen
powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
