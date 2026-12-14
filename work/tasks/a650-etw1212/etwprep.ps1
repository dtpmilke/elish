$ErrorActionPreference='Stop'
if($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64'){throw 'host'}
$boot=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
"BOOT=$boot"
if($boot -ne '2026-12-12T19:26:40.9643130+04:00'){throw 'changed boot'}
$id='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$gpu=Get-PnpDevice -PresentOnly -InstanceId $id
if($gpu.Status -ne 'OK' -or $gpu.Service -ne 'BasicDisplay'){throw 'unexpected binding'}
Get-Service Schedule,sshd,BasicDisplay,QCDX | Format-Table Name,Status
foreach($n in 'Microsoft-Windows-DxgKrnl','Microsoft-Windows-Kernel-PnP'){
    $pr=Get-WinEvent -ListProvider $n
    "$n=$($pr.Id)"
}
$driver=(Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'").PathName -replace '^\\SystemRoot\\', "$env:SystemRoot\"
if((Get-FileHash -LiteralPath $driver).Hash -ne '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'){throw 'QCDX changed'}
& logman.exe query providers | Select-String 'Adreno|QCDX|Qualcomm.*(gpu|smmu|pep|display)|DxgKrnl'
$path='C:\Program Files\Elish-GPU-0D1E-1212B'
if(Test-Path -LiteralPath $path){throw 'already exists'}
New-Item -ItemType Directory -Path $path | Out-Null
& icacls.exe $path /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F'
if($LASTEXITCODE){throw 'ACL'}
"READY=$path"


