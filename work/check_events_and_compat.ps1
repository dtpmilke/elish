# Check recent System and Application event logs for display / TDR / crash events
$since = (Get-Date).AddHours(-4)

Write-Output "=== Recent System Warning/Error Events ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since; Level=1,2,3} -MaxEvents 50 -ErrorAction SilentlyContinue | 
    Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message | Format-Table -Wrap -AutoSize | Out-String | Write-Output

Write-Output "=== Recent Application Error Events ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$since; Level=1,2} -MaxEvents 30 -ErrorAction SilentlyContinue | 
    Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message | Format-Table -Wrap -AutoSize | Out-String | Write-Output

Write-Output "=== Live DxgKrnl / Graphics Driver Events ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -MaxEvents 100 -ErrorAction SilentlyContinue | 
    Where-Object { $_.ProviderName -match 'Display|Graphics|DxgKrnl|qcdx' -or $_.Message -match 'display|gpu|video|driver' } | 
    Select-Object TimeCreated, ProviderName, Id, Message | Format-Table -Wrap -AutoSize | Out-String | Write-Output

Write-Output "=== Check OpenCL and OpenGL Compatibility Pack ==="
Get-AppxPackage -AllUsers *OpenCL* | Select-Object Name, Version, PackageFullName | Format-Table -AutoSize | Out-String | Write-Output
Get-AppxPackage -AllUsers *Compat* | Select-Object Name, Version, PackageFullName | Format-Table -AutoSize | Out-String | Write-Output
