$t1 = Get-Date '2026-11-20 15:28:00'
$t2 = Get-Date '2026-11-20 15:33:00'
$events = Get-WinEvent -Path 'C:\elish-pc\work\System.evtx' | Where-Object { $_.TimeCreated -ge $t1 -and $_.TimeCreated -le $t2 } | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message
foreach ($e in $events) {
    Write-Output "[$($e.TimeCreated)] ID=$($e.Id) ($($e.ProviderName)) [$($e.LevelDisplayName)]: $($e.Message -replace '\r?\n', ' ')"
}
