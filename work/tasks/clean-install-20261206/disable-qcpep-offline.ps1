$ErrorActionPreference = 'Stop'
$hive = 'G:\Windows\System32\config\SYSTEM'
$backup = 'C:\elish-pc\work\tasks\clean-install-20261206\SYSTEM-before-qcpep.hiv'
$report = 'C:\elish-pc\work\tasks\clean-install-20261206\qcpep-offline-fix.log'
trap {
    ("TRAP_HRESULT=" + $_.Exception.HResult + " FQID=" + $_.FullyQualifiedErrorId + " INVOCATION=" + $_.InvocationInfo.PositionMessage) | Set-Content -LiteralPath $report -Encoding ASCII
    break
}

$part = Get-Partition -DiskNumber 4 -PartitionNumber 36
if (-not $part.DriveLetter) {
    Add-PartitionAccessPath -DiskNumber 4 -PartitionNumber 36 -AccessPath 'G:\'
}

if (-not (Test-Path -LiteralPath $hive)) { throw "SYSTEM hive not found: $hive" }
Copy-Item -LiteralPath $hive -Destination $backup -Force
Start-Process "$env:SystemRoot\System32\reg.exe" -ArgumentList @('unload','HKLM\ELISH_SYSTEM') -Wait -WindowStyle Hidden | Out-Null
& reg.exe load HKLM\ELISH_SYSTEM $hive | Out-Null
try {
    $select = (& reg.exe query 'HKLM\ELISH_SYSTEM\Select' /v Current 2>&1) -join "`n"
    if ($select -notmatch 'Current\s+REG_DWORD\s+0x([0-9a-fA-F]+)') { throw "Cannot read active control set: $select" }
    $controlSet = ('ControlSet{0:D3}' -f [Convert]::ToInt32($matches[1], 16))
    $servicePath = "HKLM\ELISH_SYSTEM\$controlSet\Services\qcpep"
    $beforeText = (& reg.exe query $servicePath /v Start 2>&1) -join "`n"
    if ($beforeText -notmatch 'Start\s+REG_DWORD\s+0x([0-9a-fA-F]+)') { throw "qcpep Start value not found: $beforeText" }
    $before = [Convert]::ToInt32($matches[1], 16)
    & reg.exe add $servicePath /v Start /t REG_DWORD /d 4 /f | Out-Null
    $afterText = (& reg.exe query $servicePath /v Start 2>&1) -join "`n"
    if ($afterText -notmatch 'Start\s+REG_DWORD\s+0x([0-9a-fA-F]+)') { throw "Cannot verify qcpep Start value: $afterText" }
    $after = [Convert]::ToInt32($matches[1], 16)
    "CONTROLSET=$controlSet BEFORE_START=$before AFTER_START=$after BACKUP=$backup" | Set-Content -LiteralPath $report -Encoding ASCII
}
catch {
    ("ERROR: " + $_.Exception.Message) | Set-Content -LiteralPath $report -Encoding ASCII
    throw
}
finally {
    Start-Process "$env:SystemRoot\System32\reg.exe" -ArgumentList @('unload','HKLM\ELISH_SYSTEM') -Wait -WindowStyle Hidden | Out-Null
}
