Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=[datetime]'2026-11-06 21:04:00'} -ErrorAction SilentlyContinue | Where-Object { $_.Id -in 41,109,506,507,566,1074,6005,6006,6008,12,13,42,107,105 -or $_.ProviderName -match 'Kernel-Power|Kernel-Boot' } | Sort-Object TimeCreated | Select-Object TimeCreated,Id,@{n='m';e={(($_.Message -split "`r?`n")[0])}} | Format-Table -AutoSize -Wrap | Out-String -Width 220
$e = Get-WinEvent -FilterHashtable @{LogName='System';Id=41} -MaxEvents 1; $e.Properties | ForEach-Object { $_.Value } | Out-String
Get-Date
