$ErrorActionPreference = 'Continue'
Write-Output "== minidumps"
Get-ChildItem 'C:\Windows\Minidump' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 12 |
    ForEach-Object { "{0:yyyy-MM-dd HH:mm}  {1,10}  {2}" -f $_.LastWriteTime, $_.Length, $_.Name }
Write-Output "== full dumps"
Get-ChildItem 'C:\Windows\MEMORY.DMP' -ErrorAction SilentlyContinue |
    ForEach-Object { "{0:yyyy-MM-dd HH:mm}  {1,12}  {2}" -f $_.LastWriteTime, $_.Length, $_.Name }
Write-Output "== crash control"
$cc = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl' -ErrorAction SilentlyContinue
"CrashDumpEnabled={0}  DumpFile={1}  MinidumpDir={2}  AutoReboot={3}" -f $cc.CrashDumpEnabled, $cc.DumpFile, $cc.MinidumpDir, $cc.AutoReboot
Write-Output "== last bugcheck (from registry)"
$lbc = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl' -Name 'LastBugCheck' -ErrorAction SilentlyContinue
if ($lbc) { "LastBugCheck={0}" -f ($lbc.LastBugCheck -join ' ') } else { "no LastBugCheck value" }
Write-Output "DUMPS-DONE"
