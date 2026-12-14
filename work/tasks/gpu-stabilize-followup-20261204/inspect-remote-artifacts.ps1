$ErrorActionPreference='Continue'
Get-ChildItem 'C:\Users\user' -Recurse -File -ErrorAction SilentlyContinue |
  Where-Object { $_.Extension -in '.etl','.dmp','.log' -or $_.Name -match 'gpu|trace|context-control' } |
  Sort-Object Length -Descending | Select-Object -First 40 FullName,Length,LastWriteTime
