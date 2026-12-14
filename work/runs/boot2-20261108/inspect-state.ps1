$ErrorActionPreference = 'Stop'
$adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$fastboot = Join-Path (Split-Path $adb) 'fastboot.exe'
Write-Output ('HOST_TIME=' + (Get-Date -Format o))
& $adb devices
& $fastboot devices
Write-Output '=== BCD prepared locally; read-only enumeration ==='
$bcd = 'C:\elish-pc\work\runs\hive-20261108-afterboot\BCD'
& bcdedit.exe /store $bcd /enum all
Write-Output ('BCDEDIT_EXIT=' + $LASTEXITCODE)
Write-Output '=== Latest local evidence metadata ==='
Get-ChildItem 'C:\elish-pc\work\runs\boot2-20261108' -File | Select-Object Name,Length,LastWriteTime | Format-Table -AutoSize
Write-Output '=== Kernel debugger process state ==='
Get-Process kd -ErrorAction SilentlyContinue | Select-Object Id,StartTime | Format-Table -AutoSize
