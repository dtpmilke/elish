$ErrorActionPreference = 'Stop'
$dir = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$liveFile = "$dir\qcdxkm8250.sys"
$newFile = 'C:\elish\qcdxkm8250-p2h.sys'
$bakFile = "$dir\qcdxkm8250.sys.p2g.bak"

$newHash = (Get-FileHash $newFile -Algorithm SHA1).Hash
Write-Host "Staged p2h hash: $newHash"

# Ensure permissions
takeown /f $liveFile /a 2>&1 | Out-Null
icacls $liveFile /grant '*S-1-5-32-544:F' 2>&1 | Out-Null

if (-not (Test-Path $bakFile)) {
    Write-Host "Creating backup $bakFile..."
    Copy-Item $liveFile $bakFile -Force
}

Write-Host "Renaming live driver to temp..."
$tempOld = "$dir\qcdxkm8250.sys.old"
if (Test-Path $tempOld) { Remove-Item $tempOld -Force }
Rename-Item -Path $liveFile -NewName 'qcdxkm8250.sys.old' -Force

Write-Host "Copying p2h into place..."
Copy-Item -Path $newFile -Destination $liveFile -Force

$deployedHash = (Get-FileHash $liveFile -Algorithm SHA1).Hash
Write-Host "Deployed hash: $deployedHash"
if ($deployedHash -ne $newHash) {
    throw "Deployed hash mismatch!"
}

# Ensure \elish-brightness-sync task is enabled and running
Write-Host "Ensuring \elish-brightness-sync task is enabled..."
cmd /c "schtasks /Change /TN \elish-brightness-sync /Enable"
cmd /c "schtasks /Run /TN \elish-brightness-sync"

Write-Host "DEPLOYMENT OF P2H SUCCESSFUL!"
