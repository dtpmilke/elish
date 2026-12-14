$vcDir = "C:\Games\GTAVC\GTA Vice City"
$d3d8 = "C:\Games\d3d8.dll"

# 1. Copy d3d8to9 (Direct3D 8 to Direct3D 9 converter)
if (Test-Path $d3d8) {
    Copy-Item $d3d8 "$vcDir\d3d8.dll" -Force
    Write-Host "d3d8.dll installed to $vcDir"
}

# 2. Create play.cmd in GTA Vice City folder
$playCmd = @"
@echo off
cd /d "$vcDir"
start "" "gta-vc.exe"
"@
Set-Content -Path "$vcDir\play.cmd" -Value $playCmd -Encoding ASCII

# 3. Create Desktop shortcut
$wsh = New-Object -ComObject WScript.Shell
$lnk = $wsh.CreateShortcut("$env:USERPROFILE\Desktop\GTA Vice City.lnk")
$lnk.TargetPath = "$vcDir\play.cmd"
$lnk.WorkingDirectory = $vcDir
$lnk.IconLocation = "$vcDir\gta-vc.exe,0"
$lnk.Save()
Write-Host "Desktop shortcut created"

# 4. Check gta-vc.exe and d3d8.dll
Get-Item "$vcDir\gta-vc.exe", "$vcDir\d3d8.dll" | Select-Object Name, Length
