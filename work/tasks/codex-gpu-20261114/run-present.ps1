$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'd3d11-present-arm64.exe'
$log = Join-Path $PSScriptRoot 'd3d11-present.log'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing $exe" }
$user = (Get-CimInstance Win32_ComputerSystem).UserName
if (!$user) { throw 'No interactive user is logged in' }
$task = 'elish-adreno-present-check'
$command = '""{0}" > "{1}" 2>&1"' -f $exe, $log
$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/d /c $command"
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
if ((Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue).State -eq 'Running') {
    throw "$task is already running"
}
Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $task
"Started $task as $user. Log $log"
