$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$dir = 'C:\Games\GPU-validation-20261125'
$report = & {
    Get-Date -Format o
    Get-CimInstance Win32_OperatingSystem | Select-Object Caption,BuildNumber,Version,LastBootUpTime | Format-List
    Get-CimInstance Win32_Processor | Select-Object Name,Manufacturer,Architecture,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | Format-List
    Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,TotalPhysicalMemory | Format-List
    Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,DriverDate,VideoProcessor,CurrentHorizontalResolution,CurrentVerticalResolution,CurrentRefreshRate,PNPDeviceID | Format-List
    Get-PnpDevice -PresentOnly -Class Display | Select-Object FriendlyName,Status,Problem,InstanceID | Format-List
    Get-CimInstance Win32_PnPSignedDriver -Filter "DeviceClass='DISPLAY'" |
        Select-Object DeviceName,DriverVersion,DriverDate,DriverProviderName,InfName,IsSigned,Signer | Format-List
    $svc = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
    $svc | Select-Object Name,State,StartMode,PathName | Format-List
    if ($svc.PathName) {
        $path = $svc.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot
        $path = $path -replace '^\\\?\?\\',''
        if ($path -match '^System32\\') { $path = Join-Path $env:SystemRoot $path }
        if (Test-Path -LiteralPath $path) {
            Get-FileHash -LiteralPath $path | Format-List
            Get-AuthenticodeSignature -LiteralPath $path |
                Select-Object Status,SignatureType,@{n='Signer';e={$_.SignerCertificate.Subject}} | Format-List
        } else { "UNRESOLVED_DRIVER_FILE=$path" }
    }
    quser.exe
} | Out-String -Width 220
$report | Set-Content -LiteralPath "$dir\inventory.txt" -Encoding UTF8
$report
$query = "*[System[TimeCreated[@SystemTime >= '2026-11-25T12:23:30.000Z' and @SystemTime <= '2026-11-25T12:29:00.000Z']]]"
foreach ($ch in 'Application','System') {
    wevtutil.exe epl $ch "$dir\flatout-fl11-$ch.evtx" "/q:$query"
}
