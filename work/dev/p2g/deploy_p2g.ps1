$ErrorActionPreference = 'Stop'
$dir = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$liveFile = "$dir\qcdxkm8250.sys"
$newFile = 'C:\elish\qcdxkm8250-p2g.sys'
$bakFile = "$dir\qcdxkm8250.sys.p2f.bak"

$newHash = (Get-FileHash $newFile -Algorithm SHA1).Hash
Write-Host "Staged p2g hash: $newHash"
if ($newHash -ne '895D895F8E0EEC6E88F6F0EF4EE23DBF310BCA94') {
    throw "Hash mismatch for $newFile"
}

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

Write-Host "Copying p2g into place..."
Copy-Item -Path $newFile -Destination $liveFile -Force

$deployedHash = (Get-FileHash $liveFile -Algorithm SHA1).Hash
Write-Host "Deployed hash: $deployedHash"
if ($deployedHash -ne '895D895F8E0EEC6E88F6F0EF4EE23DBF310BCA94') {
    throw "Deployed hash mismatch!"
}

# Disable user-space brightness sync so we test pure native kernel path
Write-Host "Disabling \elish-brightness-sync task..."
cmd /c "schtasks /Change /TN \elish-brightness-sync /Disable"
Get-Process ElishBrightnessSync -EA SilentlyContinue | Stop-Process -Force -EA SilentlyContinue

Write-Host "DEPLOYMENT OF P2G SUCCESSFUL!"
