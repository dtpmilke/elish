$events = Get-WinEvent -Path "work\System_session2.evtx"
$first = $events[-1]
$last = $events[0]
Write-Host "Total events: " $events.Count
Write-Host "Oldest event: " $first.TimeCreated " | " $first.ProviderName " | " $first.Id
Write-Host "Newest event: " $last.TimeCreated " | " $last.ProviderName " | " $last.Id

Write-Host "`nEvent counts by Level:"
$events | Group-Object LevelDisplayName | Select-Object Count, Name | Format-Table -Auto

Write-Host "`nTop 15 Providers:"
$events | Group-Object ProviderName | Sort-Object Count -Descending | Select-Object -First 15 Count, Name | Format-Table -Auto
