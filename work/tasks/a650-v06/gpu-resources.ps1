$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {throw 'Wrong host'}
$d=@(Get-PnpDevice -PresentOnly | Where-Object InstanceId -like 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250*')
if ($d.Count -ne 1) { throw 'GPU0 missing or ambiguous' }
"BOOT=$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o'))"
$id=$d[0].InstanceId
$text=(& pnputil.exe /enum-devices /instanceid $id /drivers /resources /services | Out-String)
"PNP64="+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
foreach ($key in 'DEVPKEY_Device_DriverRank','DEVPKEY_Device_ProblemCode','DEVPKEY_Device_ProblemStatus','DEVPKEY_Device_DriverInfPath','DEVPKEY_Device_DriverInfSection','DEVPKEY_Device_MatchingDeviceId','DEVPKEY_Device_Service'){
    $p=Get-PnpDeviceProperty -InstanceId $id -KeyName $key -ErrorAction SilentlyContinue
    "$key=$($p.Data)"
}
Get-CimInstance Win32_PnPAllocatedResource -Filter "Dependent LIKE '%DEV_253A%'" -ErrorAction SilentlyContinue | Select-Object -First 20 | ForEach-Object {"ALLOC $($_.Antecedent)"}
Select-String -LiteralPath "$env:windir\INF\setupapi.dev.log" -Pattern 'DEV_253A.*REV_0D1E' | Select-Object -Last 10 | ForEach-Object {"SETUP $($_.LineNumber) $($_.Line.Trim())"}
