Get-WinEvent -LogName System -MaxEvents 30 | Where-Object { $_.ProviderName -match 'Display|Graphics|Dxgkrnl|qcdx' -or $_.Id -in 4101, 130, 131, 98 } | Select-Object TimeCreated, Id, ProviderName, Message | Format-List
'---nvtbb'
if (Test-Path 'C:\nvtbb.log') { Get-Content 'C:\nvtbb.log' -Tail 15 }
'---dwm'
Get-Process dwm, taskmgr -ErrorAction SilentlyContinue | Select-Object Name, Id, CPU, Responding
