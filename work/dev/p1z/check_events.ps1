$events = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-20)} -MaxEvents 30 -ErrorAction SilentlyContinue
foreach ($e in $events) {
    Write-Output "[$($e.TimeCreated.ToString('HH:mm:ss'))] ($($e.ProviderName)) [Id=$($e.Id), Level=$($e.LevelDisplayName)]: $($e.Message.Trim().Replace("`r`n", " "))"
}
