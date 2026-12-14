$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"

Write-Output "=== 1. Kill any running gta-vc ==="
taskkill /F /IM gta-vc.exe 2>$null

Write-Output "=== 2. Move SilentPatchVC to scripts\ (LoadFromScriptsOnly=1!) ==="
foreach ($f in @("SilentPatchVC.asi", "SilentPatchVC.ini")) {
    if (Test-Path "$vcDir\$f") {
        Move-Item -Path "$vcDir\$f" -Destination "$vcDir\scripts\$f" -Force
        Write-Output "Moved $f -> scripts\$f"
    }
}

Write-Output "=== 3. Remove WINXPSP3 compat layer (conflicts with d3d8to9/SilentPatch on Win11) ==="
reg delete "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" /v "$vcDir\gta-vc.exe" /f 2>$null

Write-Output "=== 4. Tune GTAVC.WidescreenFix.ini (disable SMAA on Adreno, safe defaults) ==="
$wsIni = "$vcDir\scripts\GTAVC.WidescreenFix.ini"
if (Test-Path $wsIni) {
    $c = Get-Content $wsIni -Raw
    $c = $c -replace '(?m)^SMAA\s*=\s*1', 'SMAA = 0'
    $c = $c -replace '(?m)^NoIslandLoading\s*=\s*1', 'NoIslandLoading = 0'
    Set-Content -Path $wsIni -Value $c -NoNewline
    Write-Output "Updated GTAVC.WidescreenFix.ini (SMAA=0, NoIslandLoading=0)"
}

Write-Output "=== 5. Check movies folder and scripts folder ==="
Get-ChildItem "$vcDir\scripts" | Select-Object Name, Length | Format-Table -AutoSize
if (Test-Path "$vcDir\movies") {
    Get-ChildItem "$vcDir\movies" | Select-Object Name, Length | Format-Table -AutoSize
}

Write-Output "=== 6. Launch GTA Vice City interactively ==="
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'

Start-Sleep -Seconds 6

$proc = Get-Process -Name 'gta-vc' -ErrorAction SilentlyContinue
if ($proc) {
    Write-Output "GTA running: PID=$($proc.Id) RAM=$([math]::Round($proc.WorkingSet64/1MB))MB CPU=$([math]::Round($proc.CPU,2))s Title='$($proc.MainWindowTitle)' Responding=$($proc.Responding)"
} else {
    Write-Output "GTA process NOT running after 6s!"
}

# Send Enter/Escape to skip intro movies if playing
$skip = @'
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait("{ESC}")
Start-Sleep -Milliseconds 800
[System.Windows.Forms.SendKeys]::SendWait("{ESC}")
Start-Sleep -Milliseconds 800
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
'@
$skip | Set-Content -Encoding ASCII 'C:\elish\skip_intro.ps1'
$actSkip = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-ExecutionPolicy Bypass -File C:\elish\skip_intro.ps1'
Register-ScheduledTask -TaskName 'skip_intro' -Action $actSkip -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'skip_intro'
Start-Sleep -Seconds 4
Unregister-ScheduledTask -TaskName 'skip_intro' -Confirm:$false -ErrorAction SilentlyContinue 2>$null

$proc = Get-Process -Name 'gta-vc' -ErrorAction SilentlyContinue
if ($proc) {
    Write-Output "After skip: PID=$($proc.Id) RAM=$([math]::Round($proc.WorkingSet64/1MB))MB CPU=$([math]::Round($proc.CPU,2))s Title='$($proc.MainWindowTitle)' Responding=$($proc.Responding)"
} else {
    Write-Output "After skip: GTA process NOT running!"
}

Write-Output "=== 7. Check recent crashes & User Files ==="
$userFiles = "C:\Users\user\Documents\GTA Vice City User Files"
if (Test-Path $userFiles) { Get-ChildItem $userFiles | Select-Object Name, Length | Format-Table -AutoSize }
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddMinutes(-2)} -MaxEvents 3 -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output "$($_.TimeCreated) [$($_.ProviderName)] $($_.Message.Substring(0, [Math]::Min(350, $_.Message.Length)))"
}

Write-Output "=== 8. Capture screen ==="
powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
