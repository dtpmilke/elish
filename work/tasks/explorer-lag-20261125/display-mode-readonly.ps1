$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
Get-CimInstance Win32_VideoController |
    Select-Object Name,CurrentHorizontalResolution,CurrentVerticalResolution,CurrentRefreshRate,MinRefreshRate,MaxRefreshRate |
    Format-List
$monitors = @(Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorListedSupportedSourceModes -ErrorAction SilentlyContinue | Where-Object Active)
"ACTIVE_MODE_LISTS=$($monitors.Count)"
foreach ($monitor in $monitors) {
    $monitor.MonitorSourceModes | Where-Object { $_.VerticalRefreshRateDenominator -gt 0 } |
        Select-Object HorizontalActivePixels,VerticalActivePixels,
            @{n='Hz';e={[math]::Round($_.VerticalRefreshRateNumerator/$_.VerticalRefreshRateDenominator,2)}} |
        Sort-Object HorizontalActivePixels,VerticalActivePixels,Hz -Unique | Select-Object -First 20 | Format-Table -AutoSize
}
