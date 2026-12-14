#Requires -RunAsAdministrator
param([switch]$RecoveredCopy,[switch]$SecondRun,[switch]$HeadlessRun,[switch]$PciRetry)
$ErrorActionPreference = 'Stop'
$diskName = if ($PciRetry) { 'Elish-Qemu-PciRetry-Capture.vhdx' } elseif ($HeadlessRun) { 'Elish-Qemu-Headless-Capture.vhdx' } elseif ($SecondRun) { 'Elish-Qemu-Second-Capture.vhdx' } elseif ($RecoveredCopy) { 'Elish-Qemu-Bugcheck-Capture.vhdx' } else { 'Elish-Qemu-Smoke-x64.vhdx' }
$diskPath = Join-Path $PSScriptRoot $diskName
$output = Join-Path $PSScriptRoot $(if ($PciRetry) { 'captured-pci-retry' } elseif ($HeadlessRun) { 'captured-headless' } elseif ($SecondRun) { 'captured-second' } else { 'captured-guest' })
Start-Transcript -Path (Join-Path $PSScriptRoot 'read-qemu-guest.log') -Append | Out-Null
try {
    if (Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'" |
        Where-Object { $_.CommandLine -like "*$diskPath*" }) { throw 'The target disk is in use.' }
    $vhd = Mount-VHD -Path $diskPath -ReadOnly -NoDriveLetter -Passthru
    $accessPaths = @{}
    try {
        $disk = $vhd | Get-Disk
        if ($vhd.Path -ne $diskPath -or $disk.IsBoot -or $disk.IsSystem -or -not $disk.IsReadOnly) {
            throw 'Unexpected mounted disk identity.'
        }
        if ($disk.IsOffline) { $disk | Set-Disk -IsOffline $false }
        New-Item -ItemType Directory -Path $output -Force | Out-Null
        foreach ($entry in @(@{ name = 'esp'; type = '{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}' },
                             @{ name = 'windows'; type = '{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}' })) {
            $parts = @(Get-Partition -DiskNumber $disk.Number | Where-Object GptType -eq $entry.type)
            if ($parts.Count -ne 1) { throw "Expected one $($entry.name) partition." }
            $parts[0] | Add-PartitionAccessPath -AssignDriveLetter
            $partition = Get-Partition -DiskNumber $disk.Number -PartitionNumber $parts[0].PartitionNumber
            if ($partition.DriveLetter -notmatch '^[A-Z]$') { throw 'Read-only lab volume has no drive letter.' }
            $mount = "$($partition.DriveLetter):\"
            $accessPaths[$mount] = $partition
            Write-Host "$($entry.name) $mount files: $((Get-ChildItem -LiteralPath $mount -Force | Select-Object -First 12).Name -join ', ')"
            $artifactPaths = if ($entry.name -eq 'esp') {
                @('EFI\Microsoft\Boot\boot.pnd.stl', 'EFI\Boot\bootx64.efi')
            } else {
                @('ElishQemuSmoke\guest-bootstrap.log','ElishQemuSmoke\guest-pci-smoke.log',
                    'Windows\Panther\setupact.log','Windows\Panther\setuperr.log',
                    'Windows\INF\setupapi.dev.log','Windows\Boot\EFI\boot.pnd.stl')
            }
            foreach ($relative in $artifactPaths) {
                $artifact = Join-Path $mount $relative
                if (Test-Path -LiteralPath $artifact) {
                    $target = Join-Path $output "$($entry.name)-$(Split-Path -Leaf $relative)"
                    try { Copy-Item -LiteralPath $artifact -Destination $target -Force } catch { Write-Host $_.Exception.Message }
                }
            }
        }
    } finally {
        foreach ($mount in $accessPaths.Keys) {
            $accessPaths[$mount] | Remove-PartitionAccessPath -AccessPath $mount -ErrorAction SilentlyContinue
        }
        Dismount-VHD -Path $diskPath
    }
} finally {
    Stop-Transcript | Out-Null
}
