'--- time ' + (Get-Date -Format s)
'--- AOSS'
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
($p.PSObject.Properties | Where-Object { $_.Name -like 'Sleep_*' } | ForEach-Object { $_.Name + '=' + $_.Value }) -join ' ; '
'--- events (all since 20:30 local, key ids)'
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=[datetime]'2026-11-06 20:30:00'} -ErrorAction SilentlyContinue | Where-Object { $_.Id -in 41,109,506,507,1074,6005,6006,6008,27,20,1001,12,13 } | Sort-Object TimeCreated | ForEach-Object { '{0:HH:mm:ss} {1} {2}' -f $_.TimeCreated,$_.Id,(($_.Message -split "`r?`n")[0]).Substring(0,[Math]::Min(100,(($_.Message -split "`r?`n")[0]).Length)) }
'--- PBUTTONACTION'
cmd /c 'powercfg /q SCHEME_CURRENT 4f971e89-eebd-4455-a8de-9e59040e7347 7648efa3-dd9c-4e3e-b566-50f929386280 2>&1'
'--- elishpcie.log tail'
Get-Content C:\Windows\elishpcie.log -Tail 6 -ErrorAction SilentlyContinue
'--- elishbl.log tail'
Get-Content C:\Windows\elishbl.log -Tail 14 -ErrorAction SilentlyContinue
'--- dumps'
Get-ChildItem C:\Windows\Minidump,C:\Windows\LiveKernelReports -ErrorAction SilentlyContinue | Select-Object -Last 5 FullName,LastWriteTime | Out-String
