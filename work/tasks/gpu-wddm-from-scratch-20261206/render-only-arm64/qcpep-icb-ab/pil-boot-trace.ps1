param([Parameter(Mandatory)][ValidateSet('Arm','Collect')][string]$Action)

$ErrorActionPreference = 'Stop'
$name = 'ElishPilBoot20261208Wpp'
$providers = @('{4b2ae6cb-2afc-4251-8df6-55939744250f}', '{c1fe9ae2-f88d-443f-b40c-1bb32ae012a2}')
$sessionGuid = '{278d4859-cfbe-4891-9b11-7fe146adedf5}'
$key = "HKLM:\SYSTEM\CurrentControlSet\Control\WMI\Autologger\$name"
$path = Join-Path $env:windir "System32\LogFiles\WMI\$name.etl"

if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {
    throw 'Unexpected tablet identity.'
}

if ($Action -eq 'Collect') {
    $config = Get-ItemProperty -LiteralPath $key
    if ($config.Guid -ne $sessionGuid -or $config.FileName -ne $path) {
        throw 'Trace configuration identity mismatch.'
    }
    Set-ItemProperty -LiteralPath $key -Name Start -Value 0
    & logman.exe stop $name -ets | Out-Host
    $stopStatus = $LASTEXITCODE
    foreach ($provider in $providers) { Remove-Item -LiteralPath "$key\$provider" }
    Remove-Item -LiteralPath $key
    "AUTOLOGGER_STATUS=$($config.Status) STOP_EXIT=$stopStatus"
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $data = [IO.File]::ReadAllBytes($path)
        "TRACE_SHA256=$((Get-FileHash -LiteralPath $path).Hash)"
        "TRACE_BASE64=$([Convert]::ToBase64String($data))"
    }
    return
}

if ((Test-Path -LiteralPath $key) -or (Test-Path -LiteralPath $path)) {
    throw 'This session name or output is already in use.'
}
$qcpep = Join-Path $env:windir 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
if ((Get-FileHash -LiteralPath $qcpep).Hash -ne '167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648') {
    throw 'Baseline qcpep hash mismatch.'
}
$pil = Join-Path $env:windir 'System32\DriverStore\FileRepository\qcpil8250.inf_arm64_7ee37a578d6de1fb\qcpil8250.sys'
$image = [IO.File]::ReadAllBytes($pil)
$pe = [BitConverter]::ToInt32($image, 0x3c)
if ([BitConverter]::ToUInt32($image, $pe + 8) -ne 0x6686b648 -or
    [BitConverter]::ToUInt32($image, $pe + 88) -ne 0x33e3f) {
    throw 'PIL binary does not match the archived dump.'
}

$createdProviders = @()
New-Item -Path $key | Out-Null
try {
    New-ItemProperty -Path $key -Name Guid -PropertyType String -Value $sessionGuid | Out-Null
    New-ItemProperty -Path $key -Name FileName -PropertyType String -Value $path | Out-Null
    New-ItemProperty -Path $key -Name LogFileMode -PropertyType DWord -Value 2 | Out-Null
    New-ItemProperty -Path $key -Name MaxFileSize -PropertyType DWord -Value 8 | Out-Null
    foreach ($provider in $providers) {
        $providerKey = "$key\$provider"
        New-Item -Path $providerKey | Out-Null
        $createdProviders += $providerKey
        New-ItemProperty -Path $providerKey -Name Enabled -PropertyType DWord -Value 1 | Out-Null
        New-ItemProperty -Path $providerKey -Name EnableLevel -PropertyType DWord -Value 5 | Out-Null
        New-ItemProperty -Path $providerKey -Name EnableFlags -PropertyType DWord -Value ([int]-1) | Out-Null
        if ((Get-ItemProperty -LiteralPath $providerKey).Enabled -ne 1) { throw 'Provider readback failed.' }
    }
    New-ItemProperty -Path $key -Name Start -PropertyType DWord -Value 1 | Out-Null
    if ((Get-ItemProperty -LiteralPath $key).Start -ne 1) {
        throw 'AutoLogger readback failed.'
    }
    "ARMED $name PROVIDERS=$($providers -join ',') BOOT=$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o'))"
} catch {
    foreach ($providerKey in $createdProviders) { Remove-Item -LiteralPath $providerKey }
    Remove-Item -LiteralPath $key
    throw
}
