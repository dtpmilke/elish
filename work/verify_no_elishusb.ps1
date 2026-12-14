Write-Host "=== 1. Confirm elishusb is NOT loaded ==="
Get-Service elishusb | Format-Table Name, Status, StartType -AutoSize
$drv = Get-CimInstance Win32_SystemDriver -Filter "Name='elishusb'"
Write-Host "elishusb State=$($drv.State) StartMode=$($drv.StartMode)"
if (Test-Path C:\Windows\elishusb.log) { Write-Host "elishusb.log LastWrite: $((Get-Item C:\Windows\elishusb.log).LastWriteTime)" }

Write-Host "=== 2. USB / URS status with RoleSwitchMode=3 (without elishusb) ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'URS\*' -or $_.InstanceId -like 'USB\*' -or $_.InstanceId -like '*QCOM0597*' -or $_.InstanceId -like '*QCOM257D*' -or $_.InstanceId -like '*QCOM2582*'
} | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize
