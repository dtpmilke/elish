$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 300

Write-Host "=== 1. Check critical game folders & files (rip completeness) ==="
foreach ($sub in @("models", "txd", "data", "Audio", "TEXT", "anim")) {
    $p = "$vcDir\$sub"
    if (Test-Path $p) {
        $items = Get-ChildItem $p -File -EA SilentlyContinue
        $sumMB = [math]::Round((($items | Measure-Object Length -Sum).Sum / 1MB), 1)
        Write-Host ("  {0,-8}: {1,4} files, {2,7} MB" -f $sub, $items.Count, $sumMB)
    } else {
        Write-Host "  $sub : MISSING!"
    }
}
Write-Host "gta3.img: $((Get-Item "$vcDir\models\gta3.img" -EA SilentlyContinue).Length) bytes"
Write-Host "fronten1.txd: $((Get-Item "$vcDir\models\fronten1.txd" -EA SilentlyContinue).Length) bytes"
Write-Host "american.gxt: $((Get-Item "$vcDir\TEXT\american.gxt" -EA SilentlyContinue).Length) bytes"

Write-Host "=== 2. Temporarily disable dinput8.dll (ASI loader) to isolate pure gta-vc.exe + dgVoodoo2 ==="
if (Test-Path "$vcDir\dinput8.dll") {
    Rename-Item "$vcDir\dinput8.dll" "dinput8.dll.bak" -Force
    Write-Host "Renamed dinput8.dll -> dinput8.dll.bak"
}

# Switch dgVoodoo.conf back to d3d11_fl11_0 + FullScreenMode = false (clean window)
$confPath = "$vcDir\dgVoodoo.conf"
$c = Get-Content $confPath -Raw
$c = $c -replace '(?m)^OutputAPI\s*=.*$', 'OutputAPI                           = d3d11_fl11_0'
[IO.File]::WriteAllText($confPath, $c, [Text.Encoding]::ASCII)
Write-Host "Set dgVoodoo.conf OutputAPI = d3d11_fl11_0, ready to test pure gta-vc.exe!"
