Get-ChildItem 'C:\Users\user\AppData\Local\Temp' -Recurse -File -ErrorAction SilentlyContinue |
  Sort-Object Length -Descending | Select-Object -First 15 | ForEach-Object { '{0} MB {1}' -f ([math]::Round($_.Length/1MB,1)), $_.FullName }
