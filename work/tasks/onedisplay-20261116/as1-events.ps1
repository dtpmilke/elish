# as1-events.ps1 - READ ONLY: TDR/display events and GPU PnP state (run 2026-11-17 as1)
$ErrorActionPreference = 'Continue'
'=== as1-events ' + (Get-Date -f s)
$since = (Get-Date).AddMinutes(-20)
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -match 'Display|dxgkrnl|DxgKrnl|Kernel-PnP|LiveKernel|WER' -or $_.Id -in 4101,4097,141,117 } |
  Select-Object -First 40 TimeCreated, Id, ProviderName, @{n='Msg';e={($_.Message -replace '\s+',' ').Substring(0,[Math]::Min(160,($_.Message -replace '\s+',' ').Length))}} |
  Format-Table -AutoSize | Out-String -Width 260
'--- GPU'
Get-PnpDevice -Class Display -PresentOnly -ErrorAction SilentlyContinue | Format-Table Status, Problem, FriendlyName -AutoSize | Out-String -Width 200
'--- QCDX Start=' + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
'=== done'
