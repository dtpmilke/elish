Get-Item 'C:\Users\user\AppData\Local\Temp\wct866D.tmp' | Format-List FullName,Length,CreationTime,LastWriteTime,Attributes
Get-Process | Where-Object { $_.Path -and $_.Path -like '*wct866D.tmp*' } | Select-Object Id,Name,Path
