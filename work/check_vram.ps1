# check_vram.ps1
$mm = 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MemoryManager'
if (Test-Path $mm) {
    Get-ItemProperty $mm | Format-List | Out-String | Write-Host
} else {
    Write-Host "$mm does not exist!"
}

# Check all keys in GraphicsDrivers
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' | Select-Object Name | Out-String | Write-Host
