[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$d='C:\elish-pc\work\runs\logs-20261108-bsod109'
$ev = Get-WinEvent -Path "$d\System.evtx" -ErrorAction SilentlyContinue | Where-Object { $_.TimeCreated -gt [datetime]'2026-11-07 23:40' -and $_.Id -ne 12 } | Sort-Object TimeCreated
"count " + $ev.Count
$ev | Group-Object Id,ProviderName | Sort-Object Count -Descending | Select-Object -First 25 Count,Name | Format-Table -Auto | Out-String -Width 200
"--- key events (time id provider) ---"
$ev | Where-Object { $_.Id -in 41,1001,6008,6005,6006,13,1074,7000,7001,7022,7023,7024,7026,7031,7034,219,411,20001,20003,10110 -or $_.LevelDisplayName -in 'Critical','Error' } | Select-Object -First 70 | ForEach-Object { '{0:HH:mm:ss} id={1} {2} lvl={3}' -f $_.TimeCreated,$_.Id,$_.ProviderName,$_.LevelDisplayName }
