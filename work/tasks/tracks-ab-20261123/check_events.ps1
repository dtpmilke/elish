$t = (Get-Date).AddMinutes(-30)
Write-Host "=== EVENT 1001 DETAILS ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Id=1001; StartTime=$t} -EA SilentlyContinue |
    ForEach-Object {
        Write-Host "Time: $($_.TimeCreated)"
        Write-Host $_.Message
        Write-Host "----------------------------------------"
    }
