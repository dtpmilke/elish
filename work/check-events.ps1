$ErrorActionPreference = 'Continue'
Write-Host "=== RECENT SYSTEM EVENTS (Last 30) ==="
Get-EventLog -LogName System -Newest 30 | Format-Table -AutoSize TimeGenerated, EntryType, Source, EventID, Message

Write-Host "=== RECENT APPLICATION EVENTS (Last 20) ==="
Get-EventLog -LogName Application -Newest 20 | Format-Table -AutoSize TimeGenerated, EntryType, Source, EventID, Message
