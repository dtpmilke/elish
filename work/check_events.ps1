$since = (Get-Date).AddHours(-2)
Write-Output "Events since $since :"

Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -MaxEvents 50 -ErrorAction SilentlyContinue | 
    ForEach-Object {
        "[{0:HH:mm:ss}] ({1}) [Id={2}, Level={3}]: {4}" -f $_.TimeCreated, $_.ProviderName, $_.Id, $_.LevelDisplayName, ($_.Message -replace "\r?\n", " ")
    }
