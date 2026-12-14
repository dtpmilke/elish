param([Parameter(Mandatory)][ValidateSet('Backup','Arm','Restore')][string]$Action)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters'
$key = "$root\PGCM"
$backup = Join-Path $env:USERPROFILE 'Elish-SYSTEM-before-pil-pgcm-20261208.hiv'
$oldSize = 0x0e780000
$newSize = 0x02280000

if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') { throw 'Unexpected tablet identity.' }
$driver = Join-Path $env:windir 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
if ((Get-FileHash -LiteralPath $driver).Hash -ne '167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648') { throw 'qcpep baseline changed.' }
$node = Get-Item -LiteralPath $key
if (($node.GetValue('BaseAddress') -band 0xffffffffL) -ne 0x8bd80000L -or $node.GetValueKind('Size') -ne 'DWord') {
    throw 'Unexpected PGCM configuration.'
}
$size = $node.GetValue('Size')
if ($Action -eq 'Restore') {
    if ($size -eq $oldSize) { 'PGCM_RESTORED=0x0E780000'; return }
    if ($size -ne $newSize) { throw 'PGCM changed unexpectedly.' }
    $destination = $oldSize
} else {
    if ($size -ne $oldSize) { throw 'PGCM baseline changed.' }
    $pilot = Get-Item -LiteralPath "$root\PilConfig"
    if ($pilot.GetValueNames() -contains 'DoNotReturnMemoryToHLOS') { throw 'Unexpected global PIL memory policy.' }
    $adsp = Get-Item -LiteralPath "$root\SubsystemLoad\ADSP"
    $venus = Get-Item -LiteralPath "$root\SubsystemLoad\VENUS"
    if (($adsp.GetValue('MemoryAddress') -band 0xffffffffL) -ne 0x8be00000L -or
        $adsp.GetValue('MemoryReservation') -ne 0x01a00000 -or
        ($venus.GetValue('MemoryAddress') -band 0xffffffffL) -ne 0x86e00000L) { throw 'ADSP or VENUS baseline changed.' }
    $destination = $newSize
}

if ($Action -eq 'Backup') {
    if (Test-Path -LiteralPath $backup) { throw 'Backup already exists.' }
    & reg.exe save HKLM\SYSTEM $backup
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM backup failed.' }
    "BACKUP_SHA256=$((Get-FileHash -LiteralPath $backup).Hash)"
    return
}
if (!(Test-Path -LiteralPath $backup -PathType Leaf)) { throw 'Missing SYSTEM backup.' }
Set-ItemProperty -LiteralPath $key -Name Size -Value $destination
$node = Get-Item -LiteralPath $key
$node.Flush()
if ($node.GetValue('Size') -ne $destination) { throw 'PGCM readback failed.' }
if ($Action -eq 'Arm') { "PGCM_ARMED=0x02280000 BOOT=$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o'))" }
else { 'PGCM_RESTORED=0x0E780000' }
