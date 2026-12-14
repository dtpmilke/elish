$keys = @(
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY',
    'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers',
    'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002',
    'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'
)

foreach ($k in $keys) {
    if (Test-Path $k) {
        Write-Host "=== $k ==="
        Get-ItemProperty $k | Format-List
    }
}
