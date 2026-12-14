$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
"NOW=$((Get-Date).ToString('o'))"
Get-Process -Id 12116,1652 -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,
    @{n='Start';e={$_.StartTime.ToString('o')}},SessionId | Format-Table -AutoSize
