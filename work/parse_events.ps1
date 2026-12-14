$events = Get-WinEvent -Path 'C:\elish-pc\work\System.evtx' | Where-Object { $_.Id -in 41, 1001, 6008, 1, 12, 13 } | Select-Object -First 20
foreach ($e in $events) {
    Write-Output "[$($e.TimeCreated)] ID=$($e.Id) ($($e.ProviderName)): $($e.Message -replace '\r?\n', ' ')"
}
