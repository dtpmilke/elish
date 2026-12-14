$regPath = "HKLM:\HARDWARE\ACPI\DSDT\QCOMM_\SDM8250_\00000003"
$val = (Get-ItemProperty -Path $regPath).'(default)'
if (-not $val) {
    # Sometimes it is named "00000000" or similar
    $val = (Get-Item -Path $regPath).GetValue("")
    if (-not $val) {
        $item = Get-Item -Path $regPath
        foreach ($name in $item.GetValueNames()) {
            Write-Host "Value: $name"
            $val = $item.GetValue($name)
            break
        }
    }
}
[System.IO.File]::WriteAllBytes("C:\Users\user\dsdt_live.aml", $val)
Write-Host "Written $($val.Length) bytes to C:\Users\user\dsdt_live.aml"
