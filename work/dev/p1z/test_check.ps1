$drv = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" -ErrorAction SilentlyContinue
$pnp = Get-PnpDevice -InstanceId "ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0" -ErrorAction SilentlyContinue

Write-Output "CIM Driver State: $($drv.State)"
Write-Output "CIM Driver Status: $($drv.Status)"
Write-Output "PnP FriendlyName: $($pnp.FriendlyName)"
Write-Output "PnP Status: $($pnp.Status)"
Write-Output "PnP Problem: $($pnp.Problem)"
