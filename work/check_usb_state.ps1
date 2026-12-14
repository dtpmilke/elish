Get-PnpDevice -InstanceId 'ACPI\QCOM0597*' | Select-Object Status, Problem, InstanceId, FriendlyName, Class
Get-Service -Name "elishusb" -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType
