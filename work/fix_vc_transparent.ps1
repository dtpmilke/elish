$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"

# 1. Kill current transparent gta-vc
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 400

# 2. Disable GTAVC.WidescreenFix.asi (2026 build hooks D3D8/D3D9 and conflicts with dgVoodoo2!)
if (Test-Path "$vcDir\scripts\GTAVC.WidescreenFix.asi") {
    Rename-Item "$vcDir\scripts\GTAVC.WidescreenFix.asi" "GTAVC.WidescreenFix.asi.bak" -Force
    Write-Host "Disabled GTAVC.WidescreenFix.asi (testing pure SilentPatch + dgVoodoo2)"
}

# 3. Set PresentationModel = blt_discard in dgVoodoo.conf (prevents transparent DWM SwapChain on Adreno)
$confPath = "$vcDir\dgVoodoo.conf"
$c = Get-Content $confPath -Raw
$c = $c -replace '(?m)^PresentationModel\s*=.*$', 'PresentationModel                   = blt_discard'
$c = $c -replace '(?m)^FullScreenMode\s*=.*$', 'FullScreenMode                      = true'
[IO.File]::WriteAllText($confPath, $c, [Text.Encoding]::ASCII)
Write-Host "Updated dgVoodoo.conf: PresentationModel=blt_discard, FullScreenMode=true"
Get-ChildItem "$vcDir\scripts" | Select-Object Name, Length | Format-Table -AutoSize
