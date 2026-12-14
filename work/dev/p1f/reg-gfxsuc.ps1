$k = Get-ChildItem -Path 'HKLM:\SOFTWARE\QCOM','HKLM:\SYSTEM\CurrentControlSet\Services\qcpil','HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -Recurse -ErrorAction SilentlyContinue
foreach ($i in $k) { $p = Get-ItemProperty -LiteralPath $i.PSPath -ErrorAction SilentlyContinue
  $txt = ($p.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | ForEach-Object { $_.Name + '=' + $_.Value }) -join '; '
  if (($i.Name -match 'GFX|SUC|ZAP|PIL') -or ($txt -match 'GFX|SUC|zap|mbn')) { $i.Name; '   ' + $txt } }
'--- mbn files'
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter '*suc*.mbn' -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName + ' ' + $_.Length + ' ' + (Get-FileHash -Algorithm SHA1 $_.FullName).Hash.Substring(0,8) }
