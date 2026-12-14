$ErrorActionPreference = 'Continue'
Write-Host '=== PnP Battery ==='
$batDevs = Get-PnpDevice | Where-Object {
    $_.Class -eq 'Battery' -or $_.InstanceId -match 'ELSHBAT|PNP0C0A|QCOM.*BAT' -or $_.FriendlyName -match 'Bat|ACPI-compat'
}
$batDevs | Format-Table Status, Problem, Class, InstanceId, FriendlyName -AutoSize

Write-Host '=== sc query elishbat ==='
& sc.exe query elishbat

Write-Host '=== HKLM Services\elishbat ==='
$batReg = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat'
$props = Get-ItemProperty $batReg -ErrorAction SilentlyContinue
$props | Format-List

Write-Host '=== Win32_Battery ==='
$w32 = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue
$w32 | Select-Object DeviceID, Status, BatteryStatus, EstimatedChargeRemaining, DesignCapacity, FullChargeCapacity | Format-List

$needFix = $false
if ($null -ne $props -and $null -ne $props.PSObject.Properties['Guard'] -and [int]$props.Guard -ne 0) {
    Write-Host "Guard tripped ($($props.Guard)) -> resetting to 0"
    Set-ItemProperty -Path $batReg -Name Guard -Value 0 -Type DWord
    $needFix = $true
}
$elshBat = $batDevs | Where-Object { $_.InstanceId -match 'ELSHBAT|PNP0C0A' } | Select-Object -First 1
if ($elshBat -and ($elshBat.Status -ne 'OK' -or $needFix)) {
    Write-Host "Restarting PnP device $($elshBat.InstanceId)"
    Disable-PnpDevice -InstanceId $elshBat.InstanceId -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
    Start-Sleep 2
    Enable-PnpDevice -InstanceId $elshBat.InstanceId -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
    Start-Sleep 3
    Write-Host '=== Post-fix PnP & Win32_Battery ==='
    Get-PnpDevice -InstanceId $elshBat.InstanceId | Format-Table Status, Problem, InstanceId, FriendlyName -AutoSize
    Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object DeviceID, Status, BatteryStatus, EstimatedChargeRemaining, DesignCapacity, FullChargeCapacity | Format-List
}

Write-Host '=== Dump tails (elishpcie + elish-wifi) ==='
$outDir = 'C:\elish\pkg\wifi_diag_out\phase2'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
if (Test-Path "$env:SystemRoot\elishpcie.log") {
    Get-Content "$env:SystemRoot\elishpcie.log" -Tail 200 | Set-Content (Join-Path $outDir 'elishpcie_tail.log') -Encoding utf8
}
if (Test-Path "$env:SystemRoot\elish-wifi.log") {
    Get-Content "$env:SystemRoot\elish-wifi.log" -Tail 15
}
