$events = Get-WinEvent -Path "work\Application_current.evtx" -MaxEvents 40
Write-Host "=== LATEST 40 EVENTS IN APPLICATION_CURRENT.EVTX ==="
foreach ($e in $events) {
    Write-Host ("[{0}] Id={1} Level={2} Provider={3} : {4}" -f $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'), $e.Id, $e.LevelDisplayName, $e.ProviderName, $e.Message.Replace("`r`n", " "))
}
