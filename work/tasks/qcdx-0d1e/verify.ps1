$ErrorActionPreference='Stop'
$root='C:\Program Files\Elish-GPU-0D1E-1212'
$exe="$root\gpu-choice.exe"
$hash='45F8D8BD643418DDA02FB046675B9FDD800A5E6299EDEB9ADEAAF8A9CFC122A3'
$id='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$task='Elish-0D1E-Fallback-1212'
if($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64' -or (Get-FileHash -LiteralPath $exe).Hash -ne $hash){throw 'target/hash mismatch'}
$boot=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
"BOOT=$boot"
function Show-DisplayStatus {
    $gpu=Get-PnpDevice -InstanceId $id -PresentOnly
    $drv=Get-PnpDeviceProperty -InstanceId $id -KeyName DEVPKEY_Device_DriverInfPath,DEVPKEY_Device_DriverInfSection,DEVPKEY_Device_ProblemCode
    "NODE=$($gpu.InstanceId) SERVICE=$($gpu.Service) STATUS=$($gpu.Status) PROBLEM=$($gpu.Problem)"
    $drv | ForEach-Object { "$($_.KeyName)=$($_.Data)" }
    Get-Service BasicDisplay,QCDX | Format-Table Name,Status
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
