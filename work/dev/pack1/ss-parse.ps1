$x=[xml](Get-Content -Raw 'C:\elish\ss.xml')
$ns=New-Object Xml.XmlNamespaceManager($x.NameTable)
$x.SelectNodes('//*') | Where-Object { $_.LocalName -match 'Scenario|Session|Drips|Dr' } | Select-Object -First 25 | ForEach-Object { $_.LocalName + ' ' + (($_.Attributes | ForEach-Object { $_.Name+'='+$_.Value }) -join ' ') } | ForEach-Object { if($_.Length -gt 300){$_.Substring(0,300)}else{$_} }
