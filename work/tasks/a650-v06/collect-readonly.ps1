$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {
    throw 'Unexpected Windows target'
}
$os = Get-CimInstance Win32_OperatingSystem
$boot = $os.LastBootUpTime
"HOST=$env:COMPUTERNAME ARCH=$env:PROCESSOR_ARCHITECTURE BOOT=$($boot.ToString('o')) BUILD=$($os.BuildNumber)"
$pattern = '^ACPI\\(?:VEN_QCOM&DEV_|QCOM)(253A|2509|259B|2519|252E|251B|2533|2576|250B|250C)(?:&|\\)'
$devices = @(Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPDeviceID -match $pattern })
if (-not ($devices | Where-Object PNPDeviceID -match '^ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250')) {
    throw 'Expected elish GPU0 not found'
}
$devices | Sort-Object PNPDeviceID | ForEach-Object {
    "PNP $($_.PNPDeviceID) problem=$($_.ConfigManagerErrorCode) service=$($_.Service) present=$($_.Present)"
}
Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceID -match $pattern } | ForEach-Object {
    "DRV $($_.DeviceID) inf=$($_.InfName) version=$($_.DriverVersion)"
}
$services = @($devices.Service) + @('QCDX','qcpep','qcsmmu','qciommu','qcPILC')
Get-CimInstance Win32_SystemDriver | Where-Object { $_.Name -in $services } | ForEach-Object {
    $path = $_.PathName -replace '^\\SystemRoot\\', "$env:SystemRoot\"
    $hash = if ($path -and $path -match '^[a-z]:\\Windows\\' -and (Test-Path -LiteralPath $path -PathType Leaf)) {
        (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
    }
    "SERVICE $($_.Name) state=$($_.State) mode=$($_.StartMode) sha256=$hash"
}
foreach ($log in 'Microsoft-Windows-Kernel-PnP/Configuration','Microsoft-Windows-CodeIntegrity/Operational','System') {
    $events = Get-WinEvent -FilterHashtable @{LogName=$log; StartTime=$boot} -ErrorAction SilentlyContinue |
        Where-Object { $_.Message -match 'DEV_253A|DEV_2509|QCOM25(19|9B|1B)|qcdx|qcpep|qcsmmu|qciommu|qcpil|adreno' } |
        Select-Object -First 25
    foreach ($event in $events) {
        "EVENT $log $($event.TimeCreated.ToString('o')) id=$($event.Id) $($event.Message -replace '\s+', ' ')"
    }
}
