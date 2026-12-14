$ErrorActionPreference='Stop'
$svc='HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
Set-ItemProperty $svc Start 4
if((Get-Service QCDX).Status -ne 'Stopped'){throw 'Driver still loaded'}
$target=(Get-ItemProperty $svc).ImagePath -replace '^\\SystemRoot',$env:SystemRoot
$backup='C:\elish\gpu\backup\v2m-pretest-20261104\qcdxkm8250.sys'
$expected='425BF18209A80713AE635A8C36584A226C38F49AB1EF67DFC89D3D056469E6F2'
if((Get-FileHash $backup -Algorithm SHA256).Hash -ne $expected){throw 'Backup hash mismatch'}
Copy-Item -LiteralPath $backup -Destination $target -Force
if((Get-FileHash $target -Algorithm SHA256).Hash -ne $expected){throw 'Rollback hash mismatch'}
# файл восстановлен и проверен — только теперь снимаем armed (иначе сторож разоружен при плохом файле)
Remove-Item C:\elish\gpu\armed -ErrorAction SilentlyContinue
'Rollback complete'
Get-Date -Format s
Get-ItemProperty $svc | Select-Object Start | Format-List | Out-String
Get-Service QCDX,qcsmmu,qciommu,qcpep,elishbat,elishusb,elishaud,elishwav,nvtbb | Format-Table Name,Status | Out-String
'armed='+ (Test-Path C:\elish\gpu\armed)
Get-PnpDevice | Where-Object {$_.InstanceId -like '*DEV_253A*' -or $_.InstanceId -like '*QCOM259B*'} | Format-List Status,Problem,InstanceId | Out-String
Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -like '192.0.1.*'} | Select-Object IPAddress,InterfaceAlias | Format-Table | Out-String
