$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
Start-Process -FilePath "$env:SystemRoot\System32\pnputil.exe" -ArgumentList '/restart-device', "`"$id`"" -WindowStyle Hidden
'launched'
