$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$root='C:\Program Files\Elish-GPU-0D1E-1212B'
$exe="$root\gpu-choice.exe"
$hash='45F8D8BD643418DDA02FB046675B9FDD800A5E6299EDEB9ADEAAF8A9CFC122A3'
$id='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$task='Elish-0D1E-Fallback-1212B'
if($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64' -or (Get-FileHash -LiteralPath $exe).Hash -ne $hash){throw 'target/hash mismatch'}
$boot=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
"BOOT=$boot"
function Show-DisplayStatus {
    "SAMPLE_BEGIN=$([DateTimeOffset]::Now.ToString('o'))"
    $gpu=Get-PnpDevice -InstanceId $id -PresentOnly
    $drv=Get-PnpDeviceProperty -InstanceId $id -KeyName DEVPKEY_Device_DriverInfPath,DEVPKEY_Device_DriverInfSection,DEVPKEY_Device_ProblemCode
    $problemStatus=Get-PnpDeviceProperty -InstanceId $id -KeyName DEVPKEY_Device_ProblemStatus -ErrorAction SilentlyContinue
    "ProblemStatus=$($problemStatus.Data) type=$($problemStatus.Type)"
    "NODE=$($gpu.InstanceId) SERVICE=$($gpu.Service) STATUS=$($gpu.Status) PROBLEM=$($gpu.Problem)"
    $drv | ForEach-Object { "$($_.KeyName)=$($_.Data) type=$($_.Type)" }
    "SAMPLE_END=$([DateTimeOffset]::Now.ToString('o'))"
    Get-Service BasicDisplay,QCDX | Format-Table Name,Status
}
if($boot -ne '2026-12-12T19:26:40.9643130+04:00'){throw 'changed boot'}
$gpu=Get-PnpDevice -InstanceId $id -PresentOnly
if($gpu.Status -ne 'OK' -or $gpu.Service -ne 'BasicDisplay'){throw 'changed binding'}
if((Get-FileHash C:\Windows\INF\display.inf).Hash -ne '879F6570A82C1B10FAF1FB437D387A9EF378F39A60AA6FCC84B4382218C87397' -or
   (Get-FileHash C:\Windows\INF\oem7.inf).Hash -ne 'CAD36AD14550C78994918AE4551FD7ADF4C5F7A1F7DA9EA9F034406C9B76C064'){throw 'changed package'}
$driver=(Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'").PathName -replace '^\\SystemRoot\\', "$env:SystemRoot\"
if((Get-FileHash -LiteralPath $driver).Hash -ne '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'){throw 'QCDX changed'}
if(Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue){throw 'name in use'}
$a=New-ScheduledTaskAction -Execute $exe -Argument 'probe'
$p=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 4)
Register-ScheduledTask -TaskName $task -Action $a -Principal $p -Settings $s | Out-Null
Start-ScheduledTask -TaskName $task
for($i=0;$i -lt 20;$i++){
    Start-Sleep -Seconds 1
    $t=Get-ScheduledTaskInfo -TaskName $task
    if($t.LastRunTime -gt (Get-Date).AddMinutes(-1) -and $t.LastTaskResult -eq 0){break}
}
"PROBE_TASK_RESULT=$($t.LastTaskResult) LAST=$($t.LastRunTime.ToString('o'))"
if($t.LastTaskResult -ne 0 -or $t.LastRunTime -lt (Get-Date).AddMinutes(-1)){throw 'probe task failed'}
"TASK_PROBE_OK"
$t=Get-ScheduledTask -TaskName $task
$ts=Get-ScheduledTaskInfo -TaskName $task
if($t.Actions.Execute -ne $exe -or $t.Actions.Arguments -ne 'probe' -or $ts.LastTaskResult -ne 0 -or $ts.LastRunTime -lt (Get-Date).AddMinutes(-15)){throw 'unverified fallback'}
& $exe probe
if($LASTEXITCODE -ne 0){throw 'probe failed'}
$deadline=(Get-Date).AddMinutes(6)
$a=New-ScheduledTaskAction -Execute $exe -Argument 'restore'
$timer=New-ScheduledTaskTrigger -Once -At $deadline
$startup=New-ScheduledTaskTrigger -AtStartup
Set-ScheduledTask -TaskName $task -Action $a -Trigger @($timer,$startup) | Out-Null
$t=Get-ScheduledTask -TaskName $task
$next=(Get-ScheduledTaskInfo -TaskName $task).NextRunTime
if($t.Actions.Execute -ne $exe -or $t.Actions.Arguments -ne 'restore' -or $t.State -ne 'Ready' -or $t.Triggers.Count -ne 2 -or [Math]::Abs(($next-$deadline).TotalSeconds) -gt 5){throw 'fallback unconfirmed'}
"FALLBACK_ARMED=$($next.ToString('o'))"
$session='ElishGpu0Diag1212B'
$trace="$root\gpu0.etl"
$pf="$root\gpu0-providers.txt"
if((Test-Path $trace) -or (Test-Path $pf)){throw 'previous trace'}
$guids=@('be491bba-e5b9-4ec1-bbc3-d439deb7df48','90e295fa-3deb-350a-fe79-acfa9e7b03e1','7bd40cf9-628e-3285-6f03-d062aab50cbc','57e95397-c84e-4f53-9473-56207aaa5938')
$lines=@($guids | ForEach-Object { "{$_} 0xffffffffffffffff 0xff" })
foreach($name in 'Microsoft-Windows-DxgKrnl','Microsoft-Windows-Kernel-PnP'){
    $guid=(Get-WinEvent -ListProvider $name).Id
    $lines+="{$guid} 0xffffffffffffffff 5"
}
[IO.File]::WriteAllLines($pf,[string[]]$lines,[Text.Encoding]::ASCII)
$started=$false
try{
    & logman.exe create trace $session -ets -pf $pf -o $trace -f bin -max 96 -bs 128 -nb 16 128 -ft 1
    if($LASTEXITCODE){throw 'ETW start failed'}
    $started=$true
    $query=(& logman.exe query $session -ets) -join "`n"
    if($LASTEXITCODE){throw 'ETW query failed'}
    $query
    if($query -notmatch 'DxgKrnl|802ec45a' -or $query -notmatch 'Kernel-PnP|9c205a39' -or $query -notmatch 'be491bba|QCDX'){throw 'missing trace provider'}
    if(($next-(Get-Date)).TotalSeconds -lt 180){throw 'fallback too close'}
    "SWITCH_BEGIN=$([DateTimeOffset]::Now.ToString('o'))"
    & $exe qualcomm
    "SWITCH_RC=$LASTEXITCODE"
    Show-DisplayStatus
    Start-Sleep -Seconds 3
    Show-DisplayStatus
    & pnputil.exe /enum-devices /instanceid $id /resources | Select-String '0x'
    "END_CAPTURE=$([DateTimeOffset]::Now.ToString('o'))"
} finally {
    try { if($started){
        & logman.exe stop $session -ets
        "STOP_RC=$LASTEXITCODE"
    } } finally {
      $g=Get-PnpDevice -InstanceId $id -PresentOnly -ErrorAction SilentlyContinue
      if($g.Service -ne 'BasicDisplay' -or $g.Status -ne 'OK'){
        & $exe restore
        "RESTORE_RC=$LASTEXITCODE"
        Start-Sleep -Seconds 4
      }
    }
}

Show-DisplayStatus
$t=Get-ScheduledTask -TaskName $task
$i=Get-ScheduledTaskInfo -TaskName $task
"FALLBACK=$($t.State) ACTION=$($t.Actions.Arguments) NEXT=$($i.NextRunTime) LAST=$($i.LastRunTime) RESULT=$($i.LastTaskResult)"
$g=Get-PnpDevice -InstanceId $id -PresentOnly
$inf=(Get-PnpDeviceProperty -InstanceId $id -KeyName DEVPKEY_Device_DriverInfPath).Data
$section=(Get-PnpDeviceProperty -InstanceId $id -KeyName DEVPKEY_Device_DriverInfSection).Data
if($g.Service -eq 'BasicDisplay' -and $g.Status -eq 'OK' -and $inf -eq 'display.inf' -and $section -eq 'MSBDA' -and (Get-Service BasicDisplay).Status -eq 'Running' -and $t.State -eq 'Ready' -and $t.Actions.Execute -eq $exe){
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
    if(Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue){throw 'cleanup failed'}
    "BASIC_VERIFIED_TASK_REMOVED"
}
Get-ChildItem -LiteralPath $root -Filter '*.etl' | Get-FileHash | Format-List Path,Hash


