$7z = "C:\Program Files\7-Zip\7z.exe"
$vcDir = "C:\Games\GTAVC\GTA Vice City"

Write-Host "--- Extracting DatEx.RiP ---"
& $7z x "$vcDir\DatEx.RiP" "-o$vcDir" -y | Out-Null

Write-Host "--- Extracting DatMain.RiP ---"
& $7z x "$vcDir\DatMain.RiP" "-o$vcDir" -y | Out-Null

Write-Host "--- Extracting DatAud.RiP ---"
& $7z x "$vcDir\DatAud.RiP" "-o$vcDir" -y | Out-Null

Write-Host "--- Checking DatAnim.RiP ---"
# DatAnim in Setup.bat was ccm compressed or 7z
& $7z x "$vcDir\DatAnim.RiP" "-o$vcDir" -y -ErrorAction SilentlyContinue | Out-Null

Write-Host "--- Files in $vcDir ---"
Get-ChildItem $vcDir | Select-Object Name
