# inspect_crash.ps1
$recent = (Get-Date).AddMinutes(-5)

Write-Output "=== Application Event Log (Last 5 mins) ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$recent} -ErrorAction SilentlyContinue | 
    Where-Object { $_.Id -in 1000, 1001, 1002 -or $_.Level -le 2 } | 
    Select-Object TimeCreated, Id, Message | Format-Table -Wrap -AutoSize | Out-String | Write-Output

Write-Output "=== WER Reports ==="
Get-ChildItem "C:\ProgramData\Microsoft\Windows\WER\ReportArchive" -Recurse -Filter "*msedge*" -ErrorAction SilentlyContinue | 
    Select-Object FullName, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
Get-ChildItem "C:\Users\user\AppData\Local\Microsoft\Windows\WER\ReportArchive" -Recurse -Filter "*msedge*" -ErrorAction SilentlyContinue | 
    Select-Object FullName, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== Crashpad Reports ==="
Get-ChildItem "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Crashpad\reports" -ErrorAction SilentlyContinue | 
    Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
