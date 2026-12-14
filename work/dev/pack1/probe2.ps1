Get-ChildItem C:\elish\pkg\install-*.log | Sort-Object Name | Select-Object -Last 1 | ForEach-Object { Get-Content $_.FullName -Encoding UTF8 | Select-Object -Last 45 }
'--- state:'
Get-ChildItem C:\elish\pkg\backup -Recurse | Select-Object FullName,Length | Format-Table -AutoSize | Out-String -Width 200
'--- sha1 now:'
Get-FileHash C:\Windows\System32\drivers\elishbat.sys,C:\Windows\System32\drivers\elishtsens.sys,C:\Windows\System32\drivers\nvtbb.sys,C:\Windows\System32\drivers\elishpcie.sys,C:\Windows\System32\drivers\elishsleepst.sys -Algorithm SHA1 -ErrorAction SilentlyContinue | ForEach-Object { $_.Hash.Substring(0,8) + ' ' + $_.Path }
(Get-ChildItem C:\Windows\System32\DriverStore\FileRepository\elishwav.inf_*\elishwav.sys*) | ForEach-Object { (Get-FileHash $_.FullName -Algorithm SHA1).Hash.Substring(0,8) + ' ' + $_.Name }
Test-Path HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
Get-ScheduledTask -TaskName elishsleepst_setup -ErrorAction SilentlyContinue | Select-Object TaskName,State | Format-List | Out-String
Test-Path C:\Windows\Temp\elishsleepst_system.done
