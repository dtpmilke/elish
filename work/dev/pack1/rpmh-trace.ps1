$ErrorActionPreference = 'Continue'
'--- logman query qcpep-rpmh:'
cmd /c 'logman query qcpep-rpmh -ets 2>&1' | Select-Object -First 30
'--- autologger reg:'
reg query 'HKLM\SYSTEM\CurrentControlSet\Control\WMI\Autologger\qcpep-rpmh' /s 2>&1 | Select-Object -First 30
'--- files:'
Get-ChildItem C:\Windows\System32\LogFiles\WMI -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'qcpep|rpmh' } | Select-Object Name,Length,LastWriteTime | Format-Table -AutoSize | Out-String
