$ErrorActionPreference='Stop'
$name='Elish-R11-OneFrame'
if ((Get-FileHash "$PSScriptRoot/oneframe-arm64.exe").Hash -ne 'DE2A32D81F909989DDF37514EAE86073812DF304D82507BA0ACFCBDAAC2B9016'){throw 'Probe mismatch'}
if (Test-Path "$PSScriptRoot/result"){throw 'Existing result directory'}
$user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$action=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File $PSScriptRoot/capture.ps1 -Directory $PSScriptRoot/result -OneFrame -Seconds 55"
$principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$trigger=New-ScheduledTaskTrigger -AtLogOn -User $user
$settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -ErrorAction Stop | Out-Null
"READY_TASK $name $user"
