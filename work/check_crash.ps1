$ev = Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2} -MaxEvents 5 -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'FlatOut2' }
if ($ev) {
    $ev | Select-Object -First 2 | ForEach-Object {
        Write-Output "=== $($_.TimeCreated) ==="
        Write-Output $_.Message
    }
} else {
    Write-Output "No crash event yet"
}
