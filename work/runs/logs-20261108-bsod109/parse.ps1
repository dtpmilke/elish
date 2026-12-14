$d='C:\elish-pc\work\runs\logs-20261108-bsod109'
$ev = Get-WinEvent -Path "$d\System.evtx" -ErrorAction SilentlyContinue | Where-Object { $_.TimeCreated -gt [datetime]'2026-11-07 22:00' } | Sort-Object TimeCreated
"System events since 22:00 local(PC): " + $ev.Count
$ev | Where-Object { $_.Id -in 41,1001,6008,6005,6006,7000,7001,7022,7023,7024,7026,7031,7034,219,411,20001,20003,10110,1074,12,13,100,101,102 -or $_.LevelDisplayName -in 'Critical','Error' } | Select-Object -First 80 TimeCreated,Id,ProviderName,@{n='m';e={(($_.Message -split "`n")[0]).Substring(0,[Math]::Min(150,(($_.Message -split "`n")[0]).Length))}} | Format-Table -Auto | Out-String -Width 250
