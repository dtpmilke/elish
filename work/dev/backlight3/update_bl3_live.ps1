$ErrorActionPreference = 'Stop'
$drv = 'C:\Windows\System32\drivers\elishbl.sys'
$new = 'C:\elish\pkg\elishbl-bl3.sys'
sc.exe stop elishbl | Out-Host
Start-Sleep -Seconds 1
Copy-Item $new $drv -Force
sc.exe start elishbl | Out-Host
Start-Sleep -Seconds 1
sc.exe query elishbl | Out-Host
Get-FileHash $drv -Algorithm SHA1 | Format-List
Get-Content C:\Windows\elishbl.log -Tail 8 -EA SilentlyContinue | Out-Host
