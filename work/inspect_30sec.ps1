$t1 = Get-Date '2026-11-20 15:29:40'
$t2 = Get-Date '2026-11-20 15:30:15'
$events = Get-WinEvent -Path 'C:\elish-pc\work\System.evtx' | Where-Object { $_.TimeCreated -ge $t1 -and $_.TimeCreated -le $t2 } | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message
foreach ($e in $events) {
    Write-Output "[$($e.TimeCreated)] ID=$($e.Id) ($($e.ProviderName)) [$($e.LevelDisplayName)]: $($e.Message -replace '\r?\n', ' ')"
}
