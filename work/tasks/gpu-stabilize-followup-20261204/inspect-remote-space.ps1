$ErrorActionPreference='Continue'
Get-PSDrive C | Select-Object Name,Used,Free
Get-ChildItem 'C:\Games' -Directory -Filter 'elish-context-control-*' -ErrorAction SilentlyContinue | ForEach-Object {
  $sum=(Get-ChildItem -LiteralPath $_.FullName -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
  [pscustomobject]@{Path=$_.FullName;Bytes=[int64]$sum;LastWrite=$_.LastWriteTime}
} | Sort-Object Bytes -Descending | Select-Object -First 30
