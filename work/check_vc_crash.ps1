Write-Host "=== Recent GTA Crash in Application Log ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 5 -EA SilentlyContinue | ForEach-Object {
    Write-Host "$($_.TimeCreated) [$($_.ProviderName)]"
    Write-Host $_.Message
    Write-Host "---------------------------------"
}
Write-Host "=== User Files ==="
Get-ChildItem "C:\Users\user\Documents\GTA Vice City User Files" -EA SilentlyContinue | Format-Table Name, Length, LastWriteTime -AutoSize
Write-Host "=== Running GTA? ==="
Get-Process gta-vc -EA SilentlyContinue | Format-Table Id, CPU, WorkingSet64 -AutoSize
