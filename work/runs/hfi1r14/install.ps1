[CmdletBinding(DefaultParameterSetName='Install')]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
    [Parameter(Mandatory,ParameterSetName='Install')][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProbeSHA256,
    [Parameter(Mandatory,ParameterSetName='Remove')][switch]$Remove
)
$ErrorActionPreference = 'Stop'
$task = "Elish-R14-$Run"
if ((Split-Path $PSScriptRoot -Leaf) -ne "r14-$Run") { throw 'Run path mismatch' }
if ($Remove) {
    if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $task -Confirm:$false
    }
    return
}
if (Test-Path -LiteralPath "$PSScriptRoot/result") { throw 'Run already used' }
if ((Get-FileHash -LiteralPath "$PSScriptRoot/frame-series-arm64.exe").Hash -ne $ProbeSHA256) {
    throw 'Probe SHA-256 mismatch'
}
foreach ($file in @('capture.ps1','relay.ps1')) {
    if (![IO.File]::Exists("$PSScriptRoot/$file")) { throw "Missing $file" }
}
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument (
    '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}\capture.ps1" -Run {1} -ProbeSHA256 {2}' -f $PSScriptRoot,$Run,$ProbeSHA256)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
$registered = Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Trigger $trigger -Settings $settings
if ($registered.TaskName -ne $task) { throw 'Logon task registration unconfirmed' }
"READY_TASK $task $user"
