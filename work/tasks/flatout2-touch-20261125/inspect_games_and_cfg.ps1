$ErrorActionPreference = 'Continue'
Write-Output "=== Disk Space ==="
Get-PSDrive -PSProvider FileSystem | Select-Object Name,@{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}},@{N='UsedGB';E={[math]::Round($_.Used/1GB,2)}} | Format-Table -AutoSize | Out-String | Write-Output
Write-Output "=== C:\Games ==="
Get-ChildItem C:\Games -ErrorAction SilentlyContinue | Select-Object Name,Mode,LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
Write-Output "=== Desktop ==="
Get-ChildItem C:\Users\user\Desktop -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize | Out-String | Write-Output
Write-Output "=== FlatOut 2 Savegame cfg files ==="
Get-ChildItem 'C:\Games\FlatOut 2\Savegame' -ErrorAction SilentlyContinue | Select-Object Name,Length,LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
Get-Content 'C:\Games\FlatOut 2\Savegame\options.cfg' -ErrorAction SilentlyContinue | Out-String | Write-Output
Get-Content 'C:\Games\FlatOut 2\Savegame\device.cfg' -ErrorAction SilentlyContinue | Out-String | Write-Output
