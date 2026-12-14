$src = 'C:\elish\nt\elishnt.sys'; $dst = "$env:SystemRoot\System32\drivers\elishnt.sys"
cmd /c 'pnputil /disable-device "ROOT\ELISHNT\0000" 2>&1' | Out-Null
Start-Sleep 2
cmd /c 'sc stop elishnt 2>&1' | Out-Null
Start-Sleep 2
if (-not (Test-Path "$dst.r2")) { Copy-Item $dst "$dst.r2" -Force }
try { Copy-Item $src $dst -Force -ErrorAction Stop } catch {
  try { Rename-Item $dst 'elishnt.sys.old' -Force -ErrorAction Stop; Copy-Item $src $dst -Force } catch { 'copy failed: ' + $_ }
}
Remove-Item "$env:SystemRoot\elishnt.log" -ErrorAction SilentlyContinue
(Get-FileHash $dst -Algorithm SHA1).Hash
cmd /c 'pnputil /enable-device "ROOT\ELISHNT\0000" 2>&1' | Out-Null
Start-Sleep 3
cmd /c 'pnputil /restart-device "ROOT\ELISHNT\0000" 2>&1' | Out-Null
Start-Sleep 4
cmd /c 'sc query elishnt'
Get-Content "$env:SystemRoot\elishnt.log" -TotalCount 6 -ErrorAction SilentlyContinue
