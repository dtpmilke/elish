$ErrorActionPreference = 'Continue'
$dev = Get-PnpDevice | Where-Object {$_.InstanceId -like '*DEV_253A*'} | Select-Object -First 1
if (-not $dev) { Write-Output 'GPU missing'; exit 2 }
Write-Output ('GPU: ' + $dev.InstanceId)
Write-Output ('  before: Status=' + $dev.Status + ' Problem=' + $dev.Problem)
Write-Output 'restart-device...'
& pnputil /restart-device $dev.InstanceId 2>&1 | ForEach-Object { Write-Output ("  " + $_) }
Start-Sleep 10
$dev2 = Get-PnpDevice -InstanceId $dev.InstanceId
Write-Output ('  after: Status=' + $dev2.Status + ' Problem=' + $dev2.Problem)
Write-Output 'DONE'
