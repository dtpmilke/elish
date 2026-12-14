# diag-drivers-all.ps1 — полный срез проблемных устройств/драйверов на elish
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Write-Output "=== OS ==="
$os = Get-CimInstance Win32_OperatingSystem
Write-Output ("Build: " + $os.BuildNumber + "  " + $os.Caption + "  " + $os.Version)

Write-Output "=== problem devices (ConfigManagerErrorCode != 0) ==="
Get-PnpDevice | Where-Object { $_.ConfigManagerErrorCode -ne 0 } |
  Sort-Object Class, FriendlyName |
  Format-Table Status, Class, FriendlyName, ConfigManagerErrorCode, InstanceId -AutoSize |
  Out-String -Width 400

Write-Output "=== problem codes summary ==="
Get-PnpDevice | Where-Object { $_.ConfigManagerErrorCode -ne 0 } |
  Group-Object ConfigManagerErrorCode | Sort-Object Count -Descending |
  Format-Table Count, Name -AutoSize | Out-String -Width 200

Write-Output "=== services of problem devices ==="
Get-PnpDevice | Where-Object { $_.ConfigManagerErrorCode -ne 0 } | ForEach-Object {
  $svc = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Service' -ErrorAction SilentlyContinue).Data
  $ver = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_DriverVersion' -ErrorAction SilentlyContinue).Data
  [PSCustomObject]@{ Name = $_.FriendlyName; Code = $_.ConfigManagerErrorCode; Service = $svc; DrvVer = $ver }
} | Sort-Object Name | Format-Table -AutoSize | Out-String -Width 400

Write-Output "=== pnputil /enum-devices /problem ==="
pnputil.exe /enum-devices /problem 2>&1
