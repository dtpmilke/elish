$vcDir = "C:\Games\GTAVC\GTA Vice City"
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
$confPath = "$vcDir\dgVoodoo.conf"
$c = Get-Content $confPath -Raw
$c = $c -replace '(?m)^OutputAPI\s*=.*$', 'OutputAPI                           = d3d12_fl11_0'
[IO.File]::WriteAllText($confPath, $c, [Text.Encoding]::ASCII)
Write-Host "Switched dgVoodoo.conf OutputAPI -> d3d12_fl11_0"
