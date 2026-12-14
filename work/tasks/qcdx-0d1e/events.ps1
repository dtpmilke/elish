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
$from=[datetime]::new(2026,12,12,16,16,10)
$to=$from.AddSeconds(45)
foreach($log in 'System','Application','Microsoft-Windows-Kernel-PnP/Configuration','Microsoft-Windows-CodeIntegrity/Operational','Microsoft-Windows-DxgKrnl/Operational'){
    $l=Get-WinEvent -ListLog $log -ErrorAction SilentlyContinue
    if(!$l -or !$l.IsEnabled){"LOG_UNAVAILABLE=$log";continue}
    $events=@(Get-WinEvent -FilterHashtable @{Logname=$log;StartTime=$from;EndTime=$to} -ErrorAction SilentlyContinue)
    "LOG=$log TOTAL=$($events.Count)"
    $events | Sort-Object TimeCreated | Where-Object {($_.ProviderName -match 'Dxg|Display|QCDX|Qualcomm|qcsmmu|qcpep|WHEA|Kernel-PnP|CodeIntegrity|Windows Error Reporting') -or $_.Message -match 'DEV_253A|Adreno|qcdx|qcpep|smmu|qcpil'} | Select-Object -First 25 | ForEach-Object {
       $values=($_.Properties.Value -join ' ')
       if($values -match 'DEV_253A|qcdx|adreno|qcpep|smmu|qcpil|livekernelevent' -or $_.ProviderName -match 'Dxg|Display|Qualcomm|WHEA'){
          "$($_.TimeCreated.ToString('HH:mm:ss.fff')) $($_.ProviderName) id=$($_.Id) $($values.Substring(0,[Math]::Min(500,$values.Length)))"
       }
    }
}
Get-ChildItem 'C:\Windows\LiveKernelReports' -Filter '*.dmp' -Recurse -ErrorAction SilentlyContinue | Where-Object LastWriteTime -ge $from | Select-Object -First 4 Name,Length,LastWriteTime
if(Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue){throw 'unexpected task'}
if((Get-PnpDevice -InstanceId $id -PresentOnly).Service -eq 'BasicDisplay' -and (Get-FileHash -LiteralPath $exe).Hash -eq $hash){
    Remove-Item -LiteralPath $exe -ErrorAction Stop
    if(!(Get-ChildItem -LiteralPath $root -Force)){[IO.Directory]::Delete($root,$false)}
    'TEMP_HELPER_REMOVED'
}
