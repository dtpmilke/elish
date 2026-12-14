# evdisp.ps1 - только чтение: события System с момента загрузки от дисплейных/GPU источников
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$boot} -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -match 'Display|dxg|qcdx|Qualcomm|Kernel-PnP|Monitor|BasicDisplay|Video' } |
  Select-Object -First 40 TimeCreated, ProviderName, Id, LevelDisplayName, @{n='Msg';e={($_.Message -replace '\s+',' ').Substring(0,[Math]::Min(220,($_.Message -replace '\s+',' ').Length))}} |
  Format-List
