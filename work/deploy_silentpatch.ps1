$vcDir = "C:\Games\GTAVC\GTA Vice City"
$spZip = "C:\Games\SilentPatchVC.zip"
$spUrl = "https://github.com/CookiePLMonster/SilentPatch/releases/download/1.1-BUILD34.1-SA/SilentPatchVC.zip"

taskkill /F /IM gta-vc.exe 2>$null

# Dismiss any open dialog
$pressEnter = @'
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
'@
$pressEnter | Set-Content -Encoding ASCII 'C:\elish\press_enter.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-ExecutionPolicy Bypass -File C:\elish\press_enter.ps1'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'press_enter' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'press_enter'
Start-Sleep 2
Unregister-ScheduledTask -TaskName 'press_enter' -Confirm:$false 2>$null

# Download and extract SilentPatch
Write-Host "Downloading SilentPatchVC..."
curl.exe -L -k -o $spZip $spUrl

Write-Host "Extracting SilentPatchVC to $vcDir..."
& "C:\Program Files\7-Zip\7z.exe" x $spZip "-o$vcDir" -y | Out-Null

# Set WinXP SP3 compatibility mode
reg add "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" /v "$vcDir\gta-vc.exe" /d "~ WINXPSP3" /f | Out-Null

Write-Host "Launching GTA Vice City with SilentPatch..."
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
