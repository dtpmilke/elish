$p = 'HKLM:\SYSTEM\CurrentControlSet\Enum\DISPLAY\JKA8142\3&846CC94&0&UID0'
Get-ItemProperty $p | Out-String | Write-Host
if (Test-Path "$p\Device Parameters") {
    Write-Host "=== Device Parameters ==="
    Get-ItemProperty "$p\Device Parameters" | Out-String | Write-Host
}
