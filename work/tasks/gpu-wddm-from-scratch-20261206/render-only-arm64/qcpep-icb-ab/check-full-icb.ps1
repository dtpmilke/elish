$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
"HOST=$env:COMPUTERNAME ARCH=$env:PROCESSOR_ARCHITECTURE"
$os = Get-CimInstance Win32_OperatingSystem
"BOOT=$($os.LastBootUpTime.ToString('o')) BUILD=$($os.BuildNumber)"
$pep = 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep'
$serviceConfig = Get-ItemProperty -LiteralPath $pep
$settings = Get-ItemProperty -LiteralPath "$pep\Parameters"
"QCPEP_CONFIG Start=$($serviceConfig.Start) EPM=$($settings.EnableProcessorManagement) LPIPEP=$($settings.EnableACPILPIPEP) DisableSystemLPM=$($settings.DisableSystemLPM)"
$pepImage = Join-Path $env:SystemRoot $serviceConfig.ImagePath
if (Test-Path -LiteralPath $pepImage -PathType Leaf) {
    "QCPEP_DRIVER_SHA256=$((Get-FileHash -LiteralPath $pepImage).Hash)"
}
Get-CimInstance Win32_SystemDriver |
    Where-Object Name -match '^(qcpep|qcsmmu|qciommu|qcdx.*)$' |
    Format-Table Name,State,StartMode
Get-CimInstance Win32_PnPEntity |
    Where-Object { $_.PNPDeviceID -match 'QCOM253A|DEV_253A|QCOM2509|QCOM2519' -or $_.PNPClass -eq 'Display' } |
    ForEach-Object { 'PNP {0} status={1} service={2} name={3}' -f $_.PNPDeviceID,$_.ConfigManagerErrorCode,$_.Service,$_.Name }
Get-WinEvent -FilterHashtable @{LogName='System'; Id=1001,4101; StartTime=$os.LastBootUpTime} -MaxEvents 12 -ErrorAction SilentlyContinue |
    Format-List TimeCreated,ProviderName,Id,Message
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-CodeIntegrity/Operational'; StartTime=$os.LastBootUpTime} -MaxEvents 80 -ErrorAction SilentlyContinue |
    Where-Object Message -match 'qcpep|qcdx' | Select-Object -First 6 |
    Format-List TimeCreated,Id,Message

$triangles = Get-ChildItem (Join-Path $env:USERPROFILE 'Downloads') -Directory -Filter 'elish-check*' |
    ForEach-Object { Join-Path $_.FullName 'triangle.exe' } |
    Where-Object { Test-Path -LiteralPath $_ -PathType Leaf }
$triangle = $triangles | Where-Object { (Get-FileHash -LiteralPath $_).Hash -eq 'E53CD463301C4BAED5E3C2A80B2803215468B01DE97DCA26C8FFC1195712F4A1' } |
    Select-Object -First 1
if (-not $triangle) {
    'D3D11_SKIPPED=verified test binary not found'
    return
}
$adapters = & $triangle --list
$adapters
$gpu = @($adapters | Select-String 'Adreno.*LUID=([0-9A-F]{8}:[0-9A-F]{8}).*hardware')
if ($gpu.Count -ne 1) {
    'D3D11_SKIPPED=expected one unique Adreno hardware adapter'
    return
}
& $triangle --luid $gpu[0].Matches[0].Groups[1].Value
"D3D11_EXIT=$LASTEXITCODE"
