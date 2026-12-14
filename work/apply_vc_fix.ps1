Write-Host "=== 1. Terminate hanging processes ==="
taskkill /F /IM gta-vc.exe 2>$null
taskkill /F /IM WindowsTerminal.exe 2>$null

Write-Host "=== 2. Download and install Widescreen Fix ==="
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$wsZip = "C:\Games\GTAVC.WidescreenFix.zip"
$wsUrl = "https://github.com/ThirteenAG/WidescreenFixesPack/releases/download/gtavc/GTAVC.WidescreenFix.zip"

if (-not (Test-Path $wsZip)) {
    Write-Host "Downloading GTAVC.WidescreenFix.zip..."
    curl.exe -L -k -o $wsZip $wsUrl
}

Write-Host "Extracting WidescreenFix..."
& "C:\Program Files\7-Zip\7z.exe" x $wsZip "-o$vcDir" -y | Out-Null

# Ensure d3d8.dll (d3d8to9) is in game dir
if (Test-Path "C:\Games\d3d8.dll") {
    Copy-Item "C:\Games\d3d8.dll" "$vcDir\d3d8.dll" -Force
}

Write-Host "=== 3. Launch GTA Vice City with WidescreenFix ==="
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'

Start-Sleep -Seconds 7

$proc = Get-Process | Where-Object { $_.ProcessName -like '*gta*' }
if ($proc) {
    Write-Host "GTA Process running: PID $($proc.Id), RAM: $([math]::Round($proc.WorkingSet64/1MB)) MB"
} else {
    Write-Host "GTA process not found"
}

# Capture screen
powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
