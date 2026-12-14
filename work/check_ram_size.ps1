# check_ram_size.ps1
$ram = Get-CimInstance Win32_PhysicalMemory
$totalRam = ($ram | Measure-Object -Property Capacity -Sum).Sum
Write-Host "Total RAM: $([math]::Round($totalRam / 1GB, 2)) GB"

Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize, FreePhysicalMemory | Format-List | Out-String | Write-Host
