# od1-obs.ps1 - READ ONLY (run OD1). Starts dispcfg.ps1 through the scheduled task (interactive session), prints the new lines of its log,
# present Monitor/Display PnP devices, watchdog flags and log tail. No screenshots (no CopyFromScreen).
param([string]$Label = 'obs')
$ErrorActionPreference = 'Continue'
'=== od1-obs ' + $Label + ' ' + (Get-Date -f s)
$log = 'C:\elish\gpu\dispcfg.log'
$before = 0
if (Test-Path -LiteralPath $log) { $before = @(Get-Content -LiteralPath $log).Count }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\dispcfgtask.ps1
$deadline = (Get-Date).AddSeconds(25)
$c = @()
do {
  Start-Sleep -Milliseconds 700
  if (Test-Path -LiteralPath $log) { $c = @(Get-Content -LiteralPath $log) }
} while ((Get-Date) -lt $deadline -and -not ($c.Count -gt $before -and $c[-1] -like '*dispcfg done*'))
'--- dispcfg (new lines)'
if ($c.Count -gt $before) { $c[$before..($c.Count - 1)] } else { 'NO NEW LINES' }
'--- PnP Monitor (present)'
Get-PnpDevice -Class Monitor -PresentOnly -ErrorAction SilentlyContinue | Format-Table Status, FriendlyName, InstanceId -AutoSize | Out-String -Width 220
'--- PnP Display (present)'
Get-PnpDevice -Class Display -PresentOnly -ErrorAction SilentlyContinue | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize | Out-String -Width 220
'--- flags'
Get-Item -LiteralPath C:\elish\gpu\armed, C:\elish\gpu\gpu-ok -ErrorAction SilentlyContinue | Select-Object Name, LastWriteTime | Format-Table -AutoSize | Out-String
'--- watchdog log tail'
Get-Content -LiteralPath C:\elish\gpu\log.txt -Tail 6 -ErrorAction SilentlyContinue
'=== od1-obs done'
