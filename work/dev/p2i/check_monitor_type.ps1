Get-PnpDevice -Class Monitor | Select-Object Status, FriendlyName, InstanceId, HardwareID | Format-List

$monKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\DISPLAY\JKA8142\3&846cc94&0&UID0_0"
if (Test-Path $monKey) {
    Get-ItemProperty $monKey | Format-List
    Get-ItemProperty (Join-Path $monKey "Device Parameters") -ErrorAction SilentlyContinue | Format-List
}

# Check Graphics child relations in registry if present
Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}" | ForEach-Object {
    $p = Get-ItemProperty $_.PSPath
    if ($p.DriverDesc -like "*Qualcomm*" -or $p.DriverDesc -like "*Adreno*") {
        Write-Host "Found display adapter: $($p.DriverDesc)"
        $p | Format-List *
    }
}
