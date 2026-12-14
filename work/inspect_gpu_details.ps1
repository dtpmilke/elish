# inspect_gpu_details.ps1
Write-Host "=== CLASS 4d36e968-e325-11ce-bfc1-08002be10318 ==="
$classPath = "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
Get-ChildItem $classPath | ForEach-Object {
    $sub = $_.PSPath
    $props = Get-ItemProperty $sub
    Write-Host "--- $($_.PSChildName): $($props.DriverDesc) ---"
    $props.PSObject.Properties | Where-Object { 
        $_.Name -match 'DCVS|UBWC|Cache|Freq|Clock|PState|Tdr|Preemption|Power|Fence|Wait|Sync' 
    } | ForEach-Object {
        Write-Host "  $($_.Name) = $($_.Value)"
    }
}

Write-Host "`n=== DWM REGISTRY ==="
$dwmPath = "HKLM:\SOFTWARE\Microsoft\Windows\Dwm"
if (Test-Path $dwmPath) {
    Get-ItemProperty $dwmPath | Format-List | Out-String | Write-Host
}
$dwmUserPath = "HKCU:\Software\Microsoft\Windows\DWM"
if (Test-Path $dwmUserPath) {
    Get-ItemProperty $dwmUserPath | Format-List | Out-String | Write-Host
}

Write-Host "`n=== DIRECTX REGISTRY ==="
$dxPath = "HKLM:\SOFTWARE\Microsoft\DirectX"
if (Test-Path $dxPath) {
    Get-ItemProperty $dxPath | Format-List | Out-String | Write-Host
}
$dxUserPath = "HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
if (Test-Path $dxUserPath) {
    Get-ItemProperty $dxUserPath | Format-List | Out-String | Write-Host
}

Write-Host "`n=== GRAPHICS DRIVERS ==="
Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" | Format-List | Out-String | Write-Host
