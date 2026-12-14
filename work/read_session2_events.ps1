$events = Get-WinEvent -Path "C:\elish-pc\work\System_session2.evtx" -MaxEvents 30
Write-Host "=== LATEST 30 EVENTS IN SYSTEM_SESSION2.EVTX ==="
foreach ($e in $events) {
    Write-Host ("[{0}] Id={1} Level={2} Provider={3} : {4}" -f $e.TimeCreated.ToString('HH:mm:ss'), $e.Id, $e.LevelDisplayName, $e.ProviderName, $e.Message.Replace("`r`n", " "))
}
