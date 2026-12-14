# check_browser_status.ps1
Write-Host "=== BROWSER PROCESSES ==="
$browsers = Get-Process -Name "msedge", "chrome", "firefox", "brave" -ErrorAction SilentlyContinue
if ($browsers) {
    $browsers | Select-Object ProcessName, Id, CPU, WS, Responding | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "No standard browser processes found. Listing top 10 CPU processes:"
    Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 ProcessName, Id, CPU, WS | Format-Table -AutoSize | Out-String | Write-Host
}

Write-Host "`n=== RECENT SYSTEM & APP LOGS (Last 5 mins) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 30 -ErrorAction SilentlyContinue | 
    Where-Object { $_.LevelDisplayName -match 'Ошиб|Error|Критич|Предупр|Warning' } |
    Select-Object TimeCreated, Id, ProviderName, Message | Format-Table -AutoSize | Out-String | Write-Host

Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 30 -ErrorAction SilentlyContinue | 
    Where-Object { $_.LevelDisplayName -match 'Ошиб|Error|Критич|Предупр|Warning' } |
    Select-Object TimeCreated, Id, ProviderName, Message | Format-Table -AutoSize | Out-String | Write-Host
