Get-EventLog -LogName Application -Newest 10 | Where-Object { $_.EntryType -eq 'Error' } | Format-List TimeGenerated, Source, Message
