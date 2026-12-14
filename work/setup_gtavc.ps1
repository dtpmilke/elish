$ErrorActionPreference = "Stop"
Write-Host "=== Setting up GTA Vice City on elish ==="

# 1. Check or install 7-Zip
$7z = "C:\Program Files\7-Zip\7z.exe"
if (-not (Test-Path $7z)) {
    Write-Host "Installing 7-Zip via winget..."
    winget install 7zip.7zip --accept-source-agreements --accept-package-agreements
}
if (-not (Test-Path $7z)) {
    if (Test-Path "C:\Program Files (x86)\7-Zip\7z.exe") {
        $7z = "C:\Program Files (x86)\7-Zip\7z.exe"
    }
}
Write-Host "7-Zip path: $7z"

# 2. Ensure C:\Games exists
if (-not (Test-Path "C:\Games")) {
    New-Item -ItemType Directory -Path "C:\Games" | Out-Null
}

# 3. Download GTA Vice City 7z archive if not already downloaded
$archivePath = "C:\Games\gtavc.7z"
if (-not (Test-Path $archivePath) -or ((Get-Item $archivePath).Length -lt 300000000)) {
    Write-Host "Downloading GTA Vice City (369 MB)..."
    $url = "https://archive.org/download/averanted-gta-vice-city-radio-cuts-full-rip/%5BAVeRAnTeD%5DGTA-ViceCity%5BRadio%2BCuts%5DFull-Rip.7z"
    curl.exe -L -k --retry 3 -o $archivePath $url
}
Write-Host "Archive downloaded, size: $((Get-Item $archivePath).Length) bytes"

# 4. Download d3d8to9 (translates D3D8 -> D3D9 for Adreno hardware acceleration)
$d3d8Path = "C:\Games\d3d8.dll"
if (-not (Test-Path $d3d8Path) -or ((Get-Item $d3d8Path).Length -lt 10000)) {
    Write-Host "Downloading d3d8to9 v1.16.0..."
    $d3dUrl = "https://github.com/crosire/d3d8to9/releases/download/v1.16.0/d3d8.dll"
    curl.exe -L -k --retry 3 -o $d3d8Path $d3dUrl
}

# 5. Extract archive
$destDir = "C:\Games\GTAVC"
Write-Host "Extracting to $destDir..."
& $7z x $archivePath "-o$destDir" -y | Out-Null

# Find gta-vc.exe
$exe = Get-ChildItem -Path $destDir -Filter "gta-vc.exe" -Recurse | Select-Object -First 1
if (-not $exe) {
    $exe = Get-ChildItem -Path $destDir -Filter "*.exe" -Recurse | Where-Object { $_.Name -like "*gta*" } | Select-Object -First 1
}

if ($exe) {
    $gameRoot = $exe.DirectoryName
    Write-Host "Found game executable: $($exe.FullName) in $gameRoot"
    
    # Copy d3d8.dll into game root
    Copy-Item -Path $d3d8Path -Destination "$gameRoot\d3d8.dll" -Force
    Write-Host "Installed d3d8to9 (DirectX 9 bridge) to $gameRoot\d3d8.dll"
    
    # Create play.cmd
    $playCmd = @"
@echo off
cd /d "$gameRoot"
start "" "$($exe.FullName)"
"@
    Set-Content -Path "$gameRoot\play.cmd" -Value $playCmd -Encoding ASCII
    
    # Create Desktop shortcut
    $wsh = New-Object -ComObject WScript.Shell
    $shortcut = $wsh.CreateShortcut("$env:USERPROFILE\Desktop\GTA Vice City.lnk")
    $shortcut.TargetPath = "$gameRoot\play.cmd"
    $shortcut.WorkingDirectory = $gameRoot
    $shortcut.Save()
    Write-Host "Created Desktop shortcut: GTA Vice City.lnk"
} else {
    Write-Host "Warning: Executable not found after extraction. Files in folder:"
    Get-ChildItem $destDir | Select-Object Name
}

Write-Host "=== Setup completed successfully ==="
