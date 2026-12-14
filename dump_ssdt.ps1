$ssdt = Get-ChildItem "HKLM:\HARDWARE\ACPI\SSDT" -Recurse -ErrorAction SilentlyContinue
$ssdt | Select-Object Name
