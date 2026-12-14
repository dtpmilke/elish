$ev = Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2} -MaxEvents 5 -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'FlatOut2' }
if ($ev) {
    $ev | ForEach-Object {
        Write-Output "=== $($_.TimeCreated) ==="
        Write-Output $_.Message
    }
} else {
    Write-Output "No FlatOut2 crash events found."
}
Write-Output "=== C:\elish files ==="
Get-ChildItem C:\elish -File | Select-Object Name,Length | Format-Table -AutoSize
Write-Output "=== C:\Games\FlatOut 2 files ==="
Get-ChildItem "C:\Games\FlatOut 2" -File | Select-Object Name,Length | Format-Table -AutoSize
