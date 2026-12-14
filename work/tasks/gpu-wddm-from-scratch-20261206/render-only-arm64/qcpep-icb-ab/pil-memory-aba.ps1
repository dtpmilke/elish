param([Parameter(Mandatory)][ValidateSet('Backup','Arm','Restore')][string]$Action)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$relativeKey = 'Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters\PilConfig'
$key = "HKLM:\SYSTEM\CurrentControlSet\$relativeKey"
$name = 'DoNotReturnMemoryToHLOS'
$backup = Join-Path $env:USERPROFILE 'Elish-SYSTEM-before-pil-memory-20261208.hiv'
$baseline = '167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648'

if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {
    throw 'Unexpected tablet identity.'
}
$driver = Join-Path $env:windir 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
if ((Get-FileHash -LiteralPath $driver).Hash -ne $baseline) { throw 'qcpep baseline changed.' }

$registry = Get-Item -LiteralPath $key
$present = $registry.GetValueNames() -contains $name
if ($Action -eq 'Restore') {
    if ($present) {
        if ($registry.GetValueKind($name) -ne 'DWord' -or $registry.GetValue($name) -ne 1) {
            throw 'Experiment registry value changed unexpectedly.'
        }
        Remove-ItemProperty -LiteralPath $key -Name $name
        (Get-Item -LiteralPath $key).Flush()
    }
    if ((Get-Item -LiteralPath $key).GetValueNames() -contains $name) { throw 'Rollback readback failed.' }
    'RESTORED_ORIGINAL_ABSENCE'
    return
}

if ($present) { throw 'Expected baseline without DoNotReturnMemoryToHLOS.' }
if ($Action -eq 'Backup') {
    if (Test-Path -LiteralPath $backup) { throw 'Backup already exists.' }
    & reg.exe save HKLM\SYSTEM $backup
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $backup -PathType Leaf)) { throw 'SYSTEM backup failed.' }
    "BACKUP=$backup"
    "BACKUP_SHA256=$((Get-FileHash -LiteralPath $backup).Hash)"
    'ORIGINAL_VALUE_ABSENT'
    return
}

if (!(Test-Path -LiteralPath $backup -PathType Leaf)) { throw 'Missing SYSTEM backup.' }
$device = Get-PnpDevice -PresentOnly -InstanceId 'ACPI\QCOM251B\2&DABA3FF&0'
if ($device.Status -ne 'OK') { throw 'PIL baseline device is not OK.' }
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
try {
    New-ItemProperty -LiteralPath $key -Name $name -PropertyType DWord -Value 1 | Out-Null
    $registry = Get-Item -LiteralPath $key
    $registry.Flush()
    if ($registry.GetValueKind($name) -ne 'DWord' -or $registry.GetValue($name) -ne 1) {
        throw 'Experiment registry readback failed.'
    }
    "ARMED_PIL_MEMORY=1 BOOT=$($boot.ToString('o'))"
} catch {
    $current = Get-Item -LiteralPath $key
    if ($current.GetValueNames() -contains $name -and $current.GetValue($name) -eq 1) {
        Remove-ItemProperty -LiteralPath $key -Name $name
        (Get-Item -LiteralPath $key).Flush()
    }
    throw
}
