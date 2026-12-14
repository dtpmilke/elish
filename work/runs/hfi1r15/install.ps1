[CmdletBinding(DefaultParameterSetName='Install')]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
    [Parameter(Mandatory,ParameterSetName='Install')][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProbeSHA256,
    [Parameter(Mandatory,ParameterSetName='Remove')][switch]$Remove
)
$ErrorActionPreference = 'Stop'
$programs = [Environment]::GetFolderPath('ProgramFiles')
if ($PSScriptRoot -ne (Join-Path $programs "r15-$Run")) { throw 'Use the native Program Files run directory' }
$task = "Elish-R15-$Run"
$bootTask = "$task-Boot"
$logger = "ElishFrame15-$Run"
$key = "HKLM:\SYSTEM\CurrentControlSet\Control\WMI\Autologger\$logger"
$out = Join-Path $PSScriptRoot 'result'
$admin = [Security.Principal.SecurityIdentifier]'S-1-5-32-544'
$system = [Security.Principal.SecurityIdentifier]'S-1-5-18'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]$identity).IsInRole($admin)) { throw 'Elevated administrator required' }

function Protect-RunItem($Item) {
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point: $($Item.Name)" }
    if ($Item.PSIsContainer) {
        $acl = New-Object Security.AccessControl.DirectorySecurity
        $inheritance = [Security.AccessControl.InheritanceFlags]'ObjectInherit,ContainerInherit'
    } else {
        $acl = New-Object Security.AccessControl.FileSecurity
        $inheritance = [Security.AccessControl.InheritanceFlags]::None
    }
    $acl.SetOwner($admin)
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($sid in @($admin,$system)) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl',$inheritance,'None','Allow')
        $acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $Item.FullName -AclObject $acl
    $check = Get-Acl -LiteralPath $Item.FullName
    $rules = @($check.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]))
    if ($check.GetOwner([Security.Principal.SecurityIdentifier]) -ne $admin -or
        !$check.AreAccessRulesProtected -or $rules.Count -ne 2 -or
        @($rules | Where-Object { $_.IdentityReference -notin @($admin,$system) -or $_.AccessControlType -ne 'Allow' }).Count) {
        throw "Package ACL verification failed: $($Item.Name)"
    }
}
function Remove-RunTasks {
    foreach ($name in @($bootTask,$task)) {
        $registered = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($registered) {
            if ($registered.State -in @('Running','Queued')) { Stop-ScheduledTask -TaskName $name }
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
        }
    }
}
if ($Remove) {
    if (Test-Path -LiteralPath $key) {
        if ([Guid](Get-ItemProperty -LiteralPath $key).Guid -ne [Guid]$Run) { throw 'Foreign AutoLogger key' }
        Set-ItemProperty -LiteralPath $key -Name Start -Value 0
        (Get-Item -LiteralPath $key).Flush()
        if (@(Get-EtwTraceSession -Name '*' | Where-Object Name -eq $logger).Count) {
            Stop-EtwTraceSession -Name $logger
        }
        Remove-Item -LiteralPath $key -Recurse
        (Get-Item -LiteralPath (Split-Path $key)).Flush()
    }
    Remove-RunTasks
    return
}
if ((Get-Item -LiteralPath $programs).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Program Files reparse point' }
$parentAcl = Get-Acl -LiteralPath $programs
$trusted = @($admin.Value,$system.Value,'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')
if ($parentAcl.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $trusted) { throw 'Untrusted Program Files owner' }
foreach ($rule in $parentAcl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])) {
    if ($rule.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) { continue }
    if ($rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Value -notin $trusted -and
        ([int64]$rule.FileSystemRights -band 0x500d0156)) { throw 'Untrusted writer on Program Files' }
}
if (Test-Path -LiteralPath $key) { throw 'AutoLogger already installed' }
foreach ($name in @($bootTask,$task)) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw "Task already exists: $name" }
}
if (Test-Path -LiteralPath $out) { throw 'Run already used' }
Protect-RunItem (Get-Item -LiteralPath $PSScriptRoot)
$files = @('install.ps1','startup.ps1','capture.ps1','relay.ps1','gate.ps1','etl-proof-arm64.exe','frame-series-arm64.exe')
foreach ($file in $files) {
    $item = Get-Item -LiteralPath (Join-Path $PSScriptRoot $file)
    if ($item.PSIsContainer) { throw "Expected a file: $file" }
    Protect-RunItem $item
}
if ((Get-FileHash -LiteralPath "$PSScriptRoot/frame-series-arm64.exe").Hash -ne $ProbeSHA256) { throw 'Probe SHA-256 mismatch' }
$null = New-Item -ItemType Directory -Path $out
$exe = Join-Path ([Environment]::SystemDirectory) 'WindowsPowerShell\v1.0\powershell.exe'
$taskSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
$bootAction = New-ScheduledTaskAction -Execute $exe -Argument ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}\startup.ps1" -Run {1}' -f $PSScriptRoot,$Run)
$interactive = New-ScheduledTaskAction -Execute $exe -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}\capture.ps1" -Run {1} -ProbeSHA256 {2}' -f $PSScriptRoot,$Run,$ProbeSHA256)

# Windows starts this session before the Task Scheduler and the interactive desktop.
# FileMax gives each boot its own file even if Windows crashes before the SYSTEM task disarms it.
$dwords = @{Start=0; BufferSize=64; MinimumBuffers=32; MaximumBuffers=128; ClockType=1; LogFileMode=1; MaxFileSize=512; FlushTimer=1; FileMax=16}
$providers = @(
    @('{802ec45a-1e99-4b83-9920-87c98277ba9d}',5,0x8000041),
    @('{ca11c036-0102-4a2d-a6ad-f03cfed5d3c9}',5,[int64]-1),
    @('{8c416c79-d49b-4f01-a467-e56d3aa8234c}',5,0x1000),
    @('{9e9bba3c-2e38-40cb-99f4-9e8281425164}',5,0x81),
    @('{22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716}',5,0x10),
    @('{c907307d-3a84-4f16-b826-e274b2a1fc61}',4,1)
)
$null = New-Item -Path $key -ErrorAction Stop
try {
    foreach ($name in $dwords.Keys) { $null = New-ItemProperty -LiteralPath $key -Name $name -PropertyType DWord -Value $dwords[$name] }
    $null = New-ItemProperty -LiteralPath $key -Name Guid -PropertyType String -Value ([Guid]$Run).ToString('B')
    $null = New-ItemProperty -LiteralPath $key -Name FileName -PropertyType String -Value (Join-Path $out 'frame.etl')
    foreach ($provider in $providers) {
        $p = Join-Path $key $provider[0]
        $null = New-Item -Path $p
        $null = New-ItemProperty -LiteralPath $p -Name Enabled -PropertyType DWord -Value 1
        $null = New-ItemProperty -LiteralPath $p -Name EnableLevel -PropertyType DWord -Value $provider[1]
        $null = New-ItemProperty -LiteralPath $p -Name MatchAnyKeyword -PropertyType QWord -Value $provider[2]
    }
    $boot = Register-ScheduledTask -TaskName $bootTask -Action $bootAction -Settings $taskSettings -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal (New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest)
    $user = $identity.Name
    $logon = Register-ScheduledTask -TaskName $task -Action $interactive -Settings $taskSettings -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $user) -Principal (New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest)
    if ($boot.TaskName -ne $bootTask -or $logon.TaskName -ne $task) { throw 'Task registration unconfirmed' }
    Set-ItemProperty -LiteralPath $key -Name Start -Value 1
    (Get-Item -LiteralPath $key).Flush()
    if ((Get-ItemProperty -LiteralPath $key -Name Start).Start -ne 1) { throw 'AutoLogger arm not confirmed' }
    "READY_TASK $task $user"
} catch {
    Set-ItemProperty -LiteralPath $key -Name Start -Value 0
    (Get-Item -LiteralPath $key).Flush()
    Remove-RunTasks
    Remove-Item -LiteralPath $key -Recurse
    throw
}
