$events = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-10)} -ErrorAction SilentlyContinue | Where-Object {
    $_.ProviderName -match 'Display|Dxgkrnl|qcdx' -or $_.Id -eq 4101
}
if ($events) {
    Write-Host "Found $($events.Count) graphics events"
    $events | Format-Table TimeCreated, Id, ProviderName, LevelDisplayName, Message -AutoSize | Out-String | Write-Host
} else {
    Write-Host "ZERO graphics errors or TDR events in the last 10 minutes!"
}
