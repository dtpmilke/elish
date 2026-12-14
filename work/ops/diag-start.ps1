$ErrorActionPreference = 'SilentlyContinue'

"=== QCDX Start ==="
(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -Name Start).Start

"=== Scheduled tasks at boot (non-Microsoft) ==="
Get-ScheduledTask | Where-Object {
  $_.TaskPath -notlike '\Microsoft\*' -and
  ($_.Triggers | Where-Object { $_.CimClass.CimClassName -match 'BootTrigger|LogonTrigger' })
} | ForEach-Object {
  $acts = ($_.Actions | ForEach-Object { $_.Execute + ' ' + $_.Arguments }) -join ' | '
  "{0}{1} :: {2}" -f $_.TaskPath, $_.TaskName, $acts
}

"=== Services mentioning elish/qcdx/gpu ==="
Get-CimInstance Win32_Service | Where-Object {
  $_.PathName -match 'elish|qcdx|gpu' -or $_.Name -match 'elish|qcdx|gpu'
} | ForEach-Object {
  "{0} | {1} | {2} | {3}" -f $_.Name, $_.StartMode, $_.State, $_.PathName
}

"=== Drivers (kernel) mentioning qcdx ==="
Get-CimInstance Win32_SystemDriver | Where-Object { $_.Name -match 'qcdx|elish' } |
  ForEach-Object { "{0} | {1} | {2}" -f $_.Name, $_.StartMode, $_.State }
