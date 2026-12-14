$regPath = "HKLM:\HARDWARE\ACPI\SSDT\MSFT__\00000001"
$item = Get-Item -Path $regPath
foreach ($name in $item.GetValueNames()) {
    Write-Host "Value: $name"
    $val = $item.GetValue($name)
    [System.IO.File]::WriteAllBytes("C:\Users\user\ssdt_live.aml", $val)
    Write-Host "Written $($val.Length) bytes to C:\Users\user\ssdt_live.aml"
    break
}
