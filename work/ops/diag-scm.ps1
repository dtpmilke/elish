$ErrorActionPreference = 'SilentlyContinue'
$since = (Get-Date).AddHours(-8)
"=== SCM 7040 (start type changed) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; Id=7040; StartTime=$since} |
  Where-Object { $_.Message -match 'QCDX' } |
  ForEach-Object { "{0:HH:mm:ss} {1}" -f $_.TimeCreated, ($_.Message -replace '\s+', ' ') }

"=== SCM 7000/7001/7011/7031 for QCDX ==="
Get-WinEvent -FilterHashtable @{LogName='System'; Id=7000,7001,7011,7031,7034; StartTime=$since} |
  Where-Object { $_.Message -match 'QCDX' } |
  ForEach-Object { "{0:HH:mm:ss} [{1}] {2}" -f $_.TimeCreated, $_.Id, ($_.Message -replace '\s+', ' ') }

"=== boot times ==="
Get-WinEvent -FilterHashtable @{LogName='System'; Id=12; StartTime=$since} |
  ForEach-Object { "{0:HH:mm:ss} boot" -f $_.TimeCreated }
