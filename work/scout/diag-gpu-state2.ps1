# diag-gpu-state2.ps1 — хеш драйвера в DriverStore, права SSH-пользователя, полный BCD
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Write-Output "=== hash DriverStore qcdxkm8250.sys ==="
$p = 'C:\Windows\system32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
if (Test-Path $p) {
  Get-Item $p | Format-List Length, LastWriteTime
  Write-Output ("sha1: " + (Get-FileHash $p -Algorithm SHA1).Hash)
} else { Write-Output "NOT FOUND" }

Write-Output "=== whoami /groups ==="
whoami.exe /groups | Select-String -Pattern 'S-1-5-32-544|Administrators|Medium|High'

Write-Output "=== bcdedit full enum ==="
bcdedit.exe /enum 2>&1
