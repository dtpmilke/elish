$events = Get-WinEvent -Path 'C:\elish-pc\work\System_latest.evtx' -MaxEvents 30
foreach ($e in $events) {
    Write-Output "[$($e.TimeCreated)] ID=$($e.Id) ($($e.ProviderName)) [$($e.LevelDisplayName)]: $($e.Message -replace '\r?\n', ' ')"
}
