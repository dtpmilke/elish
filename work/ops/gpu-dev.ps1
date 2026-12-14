$ErrorActionPreference = 'SilentlyContinue'
Write-Output "== DISPLAY CLASS =="
Get-PnpDevice -Class Display | ForEach-Object { "{0}|{1}|{2}" -f $_.InstanceId, $_.FriendlyName, $_.Status }
Write-Output "== QCDX SERVICE =="
Get-PnpDevice | Where-Object { $_.InstanceId -match 'QCDX|ELSH' -or $_.FriendlyName -match 'Adreno|QCDX|GPU' } | ForEach-Object { "{0}|{1}|{2}" -f $_.InstanceId, $_.FriendlyName, $_.Status }
Write-Output "== QCDX DRIVER =="
Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" | ForEach-Object { "{0}|{1}|{2}" -f $_.Name, $_.State, $_.Started }
