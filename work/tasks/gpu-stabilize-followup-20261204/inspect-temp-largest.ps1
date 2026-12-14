Get-ChildItem 'C:\Users\user\AppData\Local\Temp' -Recurse -File -ErrorAction SilentlyContinue |
  Sort-Object Length -Descending | Select-Object -First 30 FullName,Length,LastWriteTime
