$o='C:\elish\ss.xml'
powercfg /sleepstudy /output $o /xml 2>&1 | Out-String
if (Test-Path $o) { $x=[xml](Get-Content -Raw $o); $x.SleepStudy.ScenarioInstance | Select-Object -Last 6 | ForEach-Object { "{0} dur={1}s ent={2} " -f $_.Type,$_.Duration,$_.EntryTimestamp } }
Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Kernel-Power'} -MaxEvents 15 | Select-Object TimeCreated,Id,@{n='m';e={($_.Message -split "`n")[0]}} | Format-Table -AutoSize -Wrap | Out-String -Width 220
