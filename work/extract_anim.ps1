Set-Location "C:\Games\GTAVC\GTA Vice City"

Write-Host "--- Extracting DatAnim ---"
if (Test-Path "DatAnim.RiP") {
    Copy-Item "DatAnim.RiP" "DatAnim.ccm" -Force
    cmd.exe /c "ccm.exe d DatAnim.ccm DatAnim.exe"
    if (Test-Path "DatAnim.exe") {
        Write-Host "Running DatAnim.exe -y..."
        cmd.exe /c "DatAnim.exe -y"
    } else {
        Write-Host "ccm failed to produce DatAnim.exe"
    }
}

Write-Host "--- Running gta_ico.exe ---"
if (Test-Path "gta_ico.exe") {
    cmd.exe /c "gta_ico.exe"
}

Write-Host "--- Executables in GTA folder ---"
Get-ChildItem -Filter "*.exe" | Select-Object Name
