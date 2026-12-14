$ErrorActionPreference = 'Continue'

Write-Output "=== drives (FileSystem) ==="
Get-PSDrive -PSProvider FileSystem | ForEach-Object { Write-Output ("  " + $_.Name + "  ->  " + $_.Root) }

$bcd = "S:\EFI\Microsoft\Boot\BCD"
Write-Output "=== BCD candidate: $bcd ==="
if (Test-Path $bcd) {
  Write-Output ("  EXISTS, size=" + (Get-Item $bcd).Length)
  Write-Output "=== bcdedit /store ... /enum {bootmgr} ==="
  & bcdedit.exe /store $bcd /enum "{bootmgr}" 2>&1 | ForEach-Object { Write-Output ("  " + $_) }
  Write-Output "=== bcdedit /store ... /enum {69680f4d-d8d9-11f1-a795-000000005aad} ==="
  & bcdedit.exe /store $bcd /enum "{69680f4d-d8d9-11f1-a795-000000005aad}" 2>&1 | ForEach-Object { Write-Output ("  " + $_) }
} else {
  Write-Output "  NOT FOUND (ESP not mounted as S:)"
  Write-Output "=== search other drives for EFI BCD ==="
  Get-PSDrive -PSProvider FileSystem | ForEach-Object {
    $p = Join-Path $_.Root "EFI\Microsoft\Boot\BCD"
    if (Test-Path $p) { Write-Output ("  FOUND: " + $p) }
  }
}
Write-Output "=== DONE ==="
