$ErrorActionPreference='Stop'
if($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64'){throw 'host'}
$boot=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
"BOOT=$boot"
if($boot -ne '2026-12-12T15:25:45.1887630+04:00'){throw 'changed boot'}
$id='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$gpu=Get-PnpDevice -PresentOnly -InstanceId $id
if($gpu.Status -ne 'OK' -or $gpu.Service -ne 'BasicDisplay'){throw 'unexpected binding'}
Get-Service Schedule,sshd,BasicDisplay,QCDX | Format-Table Name,Status
Get-FileHash C:\Windows\INF\display.inf,C:\Windows\INF\oem7.inf,C:\Windows\System32\drivers\BasicDisplay.sys | Format-List Path,Hash
Get-ChildItem "$env:USERPROFILE\Downloads\elish-check*\triangle.exe" | Get-FileHash | Format-List Path,Hash
$path='C:\Program Files\Elish-GPU-0D1E-1212'
if(Test-Path -LiteralPath $path){throw 'already exists'}
New-Item -ItemType Directory -Path $path | Out-Null
& icacls.exe $path /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F'
if($LASTEXITCODE){throw 'ACL'}
"READY=$path"
