$ErrorActionPreference = 'Continue'

Write-Output "=== TOKEN ELEVATION (integrity level) ==="
whoami /groups 2>&1 | Select-String -Pattern "Mandatory Label|Administrators"

Write-Output ""
Write-Output "=== qcpep .sys files + sha1 ==="
Get-ChildItem -Path "C:\Windows\System32\DriverStore\FileRepository" -Recurse -Filter "qcpep*.sys" -ErrorAction SilentlyContinue | ForEach-Object {
  $h = Get-FileHash -Algorithm SHA1 $_.FullName
  Write-Output ($_.FullName)
  Write-Output ("  sha1 = " + $h.Hash)
}

Write-Output ""
Write-Output "=== DONE ==="
