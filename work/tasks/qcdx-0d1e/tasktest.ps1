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
if($boot -ne '2026-12-12T15:25:45.1887630+04:00'){throw 'changed boot'}
$gpu=Get-PnpDevice -InstanceId $id -PresentOnly
if($gpu.Status -ne 'OK' -or $gpu.Service -ne 'BasicDisplay'){throw 'changed binding'}
if((Get-FileHash C:\Windows\INF\display.inf).Hash -ne '879F6570A82C1B10FAF1FB437D387A9EF378F39A60AA6FCC84B4382218C87397' -or
   (Get-FileHash C:\Windows\INF\oem7.inf).Hash -ne 'CAD36AD14550C78994918AE4551FD7ADF4C5F7A1F7DA9EA9F034406C9B76C064'){throw 'changed package'}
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
