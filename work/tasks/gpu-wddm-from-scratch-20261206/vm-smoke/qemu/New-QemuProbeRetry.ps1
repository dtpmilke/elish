#Requires -RunAsAdministrator
param([switch]$CertUtil,[switch]$Lifecycle,[switch]$VirtioDisplay,[ValidateSet('poststart','caps','capstrace')][string]$Followup)
$ErrorActionPreference = 'Stop'
$vhd = Join-Path $PSScriptRoot 'Elish-Qemu-Fresh-x64.vhdx'
$output = Join-Path $PSScriptRoot $(if ($VirtioDisplay) { 'Elish-Qemu-VirtioDisplay-x64.qcow2' } elseif ($Followup) { "Elish-Qemu-$Followup-x64.qcow2" } elseif ($Lifecycle) { 'Elish-Qemu-Lifecycle-x64.qcow2' } elseif ($CertUtil) { 'Elish-Qemu-CertUtil-x64.qcow2' } else { 'Elish-Qemu-PciRetry-x64.qcow2' })
Start-Transcript -Path (Join-Path $PSScriptRoot 'probe-retry.log') -Append | Out-Null
try {
    if (Test-Path -LiteralPath $output) { throw 'Retry target already exists.' }
    if (Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'" |
        Where-Object { $_.CommandLine -like "*$vhd*" }) { throw 'Base disk is in use.' }
    $mounted = Mount-VHD -Path $vhd -NoDriveLetter -Passthru
    $partition = $null
    $root = $null
    try {
        $disk = $mounted | Get-Disk
        if ($mounted.Path -ne $vhd -or $disk.IsBoot -or $disk.IsSystem -or $disk.Size -ne 80GB) {
            throw 'Unexpected guest base disk.'
        }
        $parts = @(Get-Partition -DiskNumber $disk.Number | Where-Object GptType -eq '{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}')
        if ($parts.Count -ne 1 -or ($parts[0] | Get-Volume).FileSystemLabel -ne 'ELISHQWIN') {
            throw 'Unexpected Windows volume.'
        }
        $parts[0] | Add-PartitionAccessPath -AssignDriveLetter
        $partition = Get-Partition -DiskNumber $disk.Number -PartitionNumber $parts[0].PartitionNumber
        if ($partition.DriveLetter -notmatch '^[A-Z]$') { throw 'Guest volume has no drive letter.' }
        $root = "$($partition.DriveLetter):\"
        $probe = Join-Path $root 'ElishQemuSmoke\Guest-PciSmoke.ps1'
        if (-not (Test-Path -LiteralPath $probe)) { throw 'Original fixture not found.' }
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Guest-PciSmoke.ps1') -Destination $probe -Force
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Run-PciSmoke.cmd') -Destination (Split-Path -Parent $probe) -Force
        if ($VirtioDisplay) {
            $source = Join-Path $PSScriptRoot 'virtio-display'
            $guestFolder = Split-Path -Parent $probe
            $target = Join-Path $guestFolder 'virtio-display'
            New-Item -ItemType Directory -Path $target -Force | Out-Null
            Get-ChildItem -LiteralPath (Join-Path $source 'package') -File |
                Copy-Item -Destination $target -Force
            Copy-Item -LiteralPath (Join-Path $source 'Guest-DisplayOnly.ps1') -Destination $guestFolder
            Copy-Item -LiteralPath (Join-Path $source 'Run-DisplayOnly.cmd') -Destination (Join-Path $guestFolder 'Run-PciSmoke.cmd') -Force
            (Get-FileHash -LiteralPath (Join-Path $target 'viogpudo.sys')).Hash |
                Set-Content -LiteralPath (Join-Path $target 'sys.sha256') -Encoding Ascii
        }
        if ($Lifecycle -or $Followup) {
            $guestFolder = Split-Path -Parent $probe
            $hashes = @{}
            foreach ($variant in @('baseline', 'lifecycle')) {
                $build = if ($Followup -eq 'capstrace' -and $variant -eq 'lifecycle') { 'caps' }
                    elseif ($Followup -and $variant -eq 'lifecycle') { $Followup } else { $variant }
                $source = Join-Path $PSScriptRoot "package-$build"
                $target = Join-Path $guestFolder "package-$variant"
                New-Item -ItemType Directory -Path $target -Force | Out-Null
                foreach ($file in @('ElishA6xxVm.inf', 'ElishA6xxVm.sys', 'ElishA6xxVm.cat')) {
                    Copy-Item -LiteralPath (Join-Path $source $file) -Destination $target -Force
                }
                $hashes[$variant] = (Get-FileHash -LiteralPath (Join-Path $source 'ElishA6xxVm.sys')).Hash
            }
            $hashes | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $guestFolder 'lifecycle-hashes.json') -Encoding Ascii
        }
    } finally {
        if ($root) { $partition | Remove-PartitionAccessPath -AccessPath $root }
        Dismount-VHD -Path $vhd
    }
    $image = Join-Path $PSScriptRoot 'runtime\qemu-img.exe'
    & $image convert -f vhdx -O qcow2 $vhd $output
    if ($LASTEXITCODE) { throw 'Retry conversion failed.' }
    & $image check -f qcow2 $output
    if ($LASTEXITCODE) { throw 'Retry QCOW2 integrity check failed.' }
    if ($VirtioDisplay) { Write-Output 'QEMU_VIRTIO_DISPLAY_READY' }
    elseif ($Followup) { Write-Output "QEMU_${Followup}_READY" }
    elseif ($Lifecycle) { Write-Output 'QEMU_LIFECYCLE_READY' }
    elseif ($CertUtil) { Write-Output 'QEMU_CERTUTIL_READY' }
    else { Write-Output 'QEMU_PCI_RETRY_READY' }
} finally {
    Stop-Transcript | Out-Null
}
