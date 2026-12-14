$ErrorActionPreference = 'Continue'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
New-Item -ItemType Directory -Force C:\elish\logs | Out-Null
foreach ($l in 'elishnt.log','elishgpu.log') { if (Test-Path "$env:SystemRoot\$l") { Copy-Item "$env:SystemRoot\$l" "C:\elish\logs\$l.$ts" -Force } }
function Swap($dev, $svc, $name, $src) {
  $dst = "$env:SystemRoot\System32\drivers\$name.sys"
  cmd /c "pnputil /disable-device ""$dev"" 2>&1" | Out-Null; Start-Sleep 2
  cmd /c "sc stop $svc 2>&1" | Out-Null; Start-Sleep 2
  if (-not (Test-Path "$dst.prev")) { Copy-Item $dst "$dst.prev" -Force }
  try { Copy-Item $src $dst -Force -ErrorAction Stop } catch { try { Rename-Item $dst "$name.sys.old$ts" -Force -ErrorAction Stop; Copy-Item $src $dst -Force } catch { "copy failed: $_" } }
  "$name " + (Get-FileHash $dst -Algorithm SHA1).Hash
}
Swap 'ROOT\ELISHNT\0000' 'elishnt' 'elishnt' 'C:\elish\r7d\elishnt-r7.sys'
Swap 'ROOT\ELISHGPU\0000' 'elishgpu' 'elishgpu' 'C:\elish\r7d\elishgpu-d.sys'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishgpu'
New-ItemProperty $k -Name StageD -Value 1 -PropertyType DWord -Force | Out-Null
Remove-Item "$env:SystemRoot\elishnt.log","$env:SystemRoot\elishgpu.log" -ErrorAction SilentlyContinue
cmd /c 'pnputil /enable-device "ROOT\ELISHNT\0000" 2>&1' | Out-Null; Start-Sleep 3
cmd /c 'pnputil /restart-device "ROOT\ELISHNT\0000" 2>&1' | Out-Null
cmd /c 'pnputil /enable-device "ROOT\ELISHGPU\0000" 2>&1' | Out-Null; Start-Sleep 3
cmd /c 'pnputil /restart-device "ROOT\ELISHGPU\0000" 2>&1' | Out-Null
Start-Sleep 6
cmd /c 'sc query elishnt' | Select-String STATE
cmd /c 'sc query elishgpu' | Select-String STATE
"--- elishnt.log"; Get-Content "$env:SystemRoot\elishnt.log" -TotalCount 6 -ErrorAction SilentlyContinue | ForEach-Object { if ($_.Length -gt 400) { $_.Substring(0,400) } else { $_ } }
"--- elishgpu.log"; Get-Content "$env:SystemRoot\elishgpu.log" -TotalCount 30 -ErrorAction SilentlyContinue
