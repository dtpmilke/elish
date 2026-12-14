# check_shader_cache.ps1
$d3dCache = "C:\Users\user\AppData\Local\D3DSCache"
if (Test-Path $d3dCache) {
    Get-ChildItem $d3dCache -Recurse | Select-Object FullName, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "D3DSCache does not exist!"
}

# Check GraphicsDrivers keys
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' | Format-List | Out-String | Write-Host
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler' -ErrorAction SilentlyContinue | Format-List | Out-String | Write-Host
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Power' -ErrorAction SilentlyContinue | Format-List | Out-String | Write-Host
