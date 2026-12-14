# Extract ACPI tables from Windows registry or firmware
$tables = Get-ChildItem "HKLM:\HARDWARE\ACPI\DSDT" -Recurse
$tables | Select-Object Name
