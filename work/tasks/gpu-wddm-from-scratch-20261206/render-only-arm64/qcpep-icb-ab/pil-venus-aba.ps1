param([Parameter(Mandatory)][ValidateSet('Backup','Arm','Restore')][string]$Action)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$base = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters'
$key = "$base\SubsystemLoad\VENUS"
$backup = Join-Path $env:USERPROFILE 'Elish-SYSTEM-before-pil-venus-20261208.hiv'
$oldAddress = [uint32]0x96e00000L
$newAddress = [uint32]0x86e00000L

if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') { throw 'Unexpected tablet identity.' }
$driver = Join-Path $env:windir 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
if ((Get-FileHash -LiteralPath $driver).Hash -ne '167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648') {
    throw 'qcpep baseline changed.'
}
if ((Get-Item -LiteralPath "$base\PilConfig").GetValueNames() -contains 'DoNotReturnMemoryToHLOS') {
    throw 'Unexpected global PIL memory policy.'
}
$node = Get-Item -LiteralPath $key
if ($node.GetValueKind('MemoryAddress') -ne 'DWord' -or $node.GetValue('MemoryReservation') -ne 0x500000) {
    throw 'Unexpected VENUS configuration.'
}
$current = $node.GetValue('MemoryAddress') -band 0xffffffffL
if ($Action -eq 'Restore') {
    if ($current -eq $oldAddress) { 'VENUS_RESTORED=0x96E00000'; return }
    if ($current -ne $newAddress) { throw 'VENUS address changed unexpectedly.' }
    $destination = $oldAddress
} else {
    if ($current -ne $oldAddress) { throw 'VENUS baseline changed.' }
    $destination = $newAddress
}

if ($Action -eq 'Backup') {
    if (Test-Path -LiteralPath $backup) { throw 'Backup already exists.' }
    & reg.exe save HKLM\SYSTEM $backup
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM backup failed.' }
    "BACKUP_SHA256=$((Get-FileHash -LiteralPath $backup).Hash)"
    return
}

if (!(Test-Path -LiteralPath $backup -PathType Leaf)) { throw 'Missing SYSTEM backup.' }
$value = [BitConverter]::ToInt32([BitConverter]::GetBytes([uint32]$destination), 0)
Set-ItemProperty -LiteralPath $key -Name MemoryAddress -Value $value
$node = Get-Item -LiteralPath $key
$node.Flush()
if (($node.GetValue('MemoryAddress') -band 0xffffffffL) -ne $destination) { throw 'VENUS readback failed.' }
if ($Action -eq 'Arm') {
    "VENUS_ARMED=0x86E00000 BOOT=$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o'))"
} else {
    'VENUS_RESTORED=0x96E00000'
}
