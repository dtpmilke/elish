$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$os=Get-CimInstance Win32_OperatingSystem
"NOW=$((Get-Date).ToString('o')) LAST_BOOT=$($os.LastBootUpTime.ToString('o'))"
Get-Process -Name notepad,AutoRun,setup,msiexec,speed -ErrorAction SilentlyContinue |
    Select-Object ProcessName,Id,SessionId,StartTime | Format-Table -AutoSize
$setup=Get-ScheduledTask -TaskName 'elish-NFSU-install-20261125' -ErrorAction SilentlyContinue
if ($setup) { "NFS_SETUP_TASK=$($setup.State)" }
wpr.exe -status
