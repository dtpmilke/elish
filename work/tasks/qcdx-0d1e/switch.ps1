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
& $exe qualcomm
$rc=$LASTEXITCODE
"SWITCH_RC=$rc"
Start-Sleep -Seconds 5
Show-DisplayStatus
$gpu=Get-PnpDevice -InstanceId $id -PresentOnly
if($rc -ne 0 -or $gpu.Status -ne 'OK' -or $gpu.Service -ne 'QCDX'){
    'SWITCH_NOT_HEALTHY'
    Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Kernel-PnP/Configuration';StartTime=(Get-Date).AddMinutes(-2)} -ErrorAction SilentlyContinue | Where-Object {$_.Message -like '*DEV_253A*'} | Select-Object -First 4 | ForEach-Object {"EVENT=$($_.Id) $($_.Properties.Value -join ' ')"}
    if($gpu.Service -ne 'BasicDisplay' -or $gpu.Status -ne 'OK' -or $rc -eq 7){
        & $exe restore
        "RESTORE_RC=$LASTEXITCODE"
        Start-Sleep -Seconds 4
        Show-DisplayStatus
    }
} else {
    $tri="$env:USERPROFILE\Downloads\elish-check\triangle.exe"
    if((Get-FileHash -LiteralPath $tri).Hash -ne 'E53CD463301C4BAED5E3C2A80B2803215468B01DE97DCA26C8FFC1195712F4A1'){throw 'triangle hash'}
    $list=& $tri --list
    $list
    $found=@($list | Select-String 'Adreno.*LUID=([0-9A-F]{8}:[0-9A-F]{8}).*hardware')
    if($found.Count -eq 1){& $tri --luid $found[0].Matches[0].Groups[1].Value; "TRIANGLE_RC=$LASTEXITCODE"}
    Show-DisplayStatus
}
