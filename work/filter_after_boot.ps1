$events = Get-WinEvent -Path "C:\elish-pc\work\System_session2.evtx" | Where-Object { $_.TimeCreated -ge (Get-Date "2026-11-20 20:22:00") }
Write-Host ("Total events after 20:22:00: " + $events.Count)
foreach ($e in ($events | Select-Object -First 40)) {
    Write-Host ("[{0}] Id={1} Level={2} Provider={3} : {4}" -f $e.TimeCreated.ToString('HH:mm:ss.fff'), $e.Id, $e.LevelDisplayName, $e.ProviderName, $e.Message.Replace("`r`n", " "))
}
