# check_adapter_restart.ps1
Write-Host "=== SYSTEM LOG (Graphics / Display / TDR) ==="
$events = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -ErrorAction SilentlyContinue |
    Where-Object { 
        $_.Id -eq 4101 -or 
        $_.ProviderName -match 'Display|Dxgkrnl|qcdx' -or 
        $_.LevelDisplayName -match 'Ошиб|Error|Критич|Предупр|Warning'
    }
if ($events) {
    Write-Host "Found $($events.Count) events in last 5 minutes:"
    $events | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "No System warning/error events in last 5 minutes."
}

Write-Host "`n=== PNP DEVICE STATUS (Display) ==="
Get-PnpDevice -Class Display | Select-Object FriendlyName, Status, Problem | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "`n=== DWM PROCESS HEALTH ==="
Get-Process -Name "dwm" -ErrorAction SilentlyContinue | Select-Object Id, StartTime, CPU, WS, Responding | Format-Table -AutoSize | Out-String | Write-Host
