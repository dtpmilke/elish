# e1g-ev.ps1 — только чтение: события PnP/дисплея с 23:00, история log.txt.
$t = Get-Date '2026-11-11 23:00'
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$t} -EA SilentlyContinue |
  ? { $_.ProviderName -match 'PnP|Display|Dxg|UserPnp|Service Control|DeviceSetup' -or $_.Message -match '253A|QCDX|qcdx' } |
  Select-Object -First 40 TimeCreated, Id, ProviderName, @{n='Msg';e={($_.Message -replace '\s+',' ').Substring(0,[Math]::Min(300,($_.Message -replace '\s+',' ').Length))}} |
  Format-List | Out-String -Width 400
Get-WinEvent -LogName 'Microsoft-Windows-Kernel-PnP/Configuration' -MaxEvents 15 -EA SilentlyContinue |
  ? { $_.TimeCreated -gt $t } |
  Select-Object TimeCreated, Id, @{n='Msg';e={($_.Message -replace '\s+',' ').Substring(0,[Math]::Min(300,($_.Message -replace '\s+',' ').Length))}} |
  Format-List | Out-String -Width 400
"--- log.txt"
Get-Content C:\elish\gpu\log.txt -Tail 20
"--- GraphicsDrivers"
cmd /c 'reg query HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers 2>&1'
