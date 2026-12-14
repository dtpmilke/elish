# check_edge_logs.ps1
$edgeData = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data"
if (Test-Path $edgeData) {
    Write-Host "=== EDGE RECENT LOGS & CACHE ==="
    Get-ChildItem $edgeData -Recurse -Filter "*.log" -ErrorAction SilentlyContinue | 
        Select-Object FullName, Length, LastWriteTime | 
        Format-Table -AutoSize | Out-String | Write-Host
}

# Check GPU process crash events
Get-WinEvent -FilterHashtable @{LogName='Application'; ProviderName='Microsoft Edge'} -MaxEvents 10 -ErrorAction SilentlyContinue |
    Format-Table TimeCreated, Id, Message -AutoSize | Out-String | Write-Host
