#Requires -RunAsAdministrator
param([switch]$NativeQemu)
$ErrorActionPreference = 'Stop'
$iso = Join-Path (Split-Path -Parent $PSScriptRoot) 'Windows11-LTSC-2024-x64.iso'
$diskName = if ($NativeQemu) { 'Elish-Qemu-Fresh-x64' } else { 'Elish-Qemu-Smoke-x64' }
$vhd = Join-Path $PSScriptRoot "$diskName.vhdx"
$oldVmId = [guid]'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
Start-Transcript -Path (Join-Path $PSScriptRoot 'prepare-disk.log') -Append | Out-Null
try {
    if ((Get-VM | Where-Object Id -eq $oldVmId) -or
        (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $PSScriptRoot) 'hyperv\Elish-A6xx-Smoke-x64.vhdx'))) {
        throw 'The retired Hyper-V VM or disk still exists.'
    }
    if (Test-Path -LiteralPath $vhd) { throw "Target disk already exists: $vhd" }
    if ((Get-FileHash -LiteralPath $iso).Hash -ne '67CEC5865EAA037A72DDC633A717A10A2BED50778862267223DDB9C60EF5DA68') {
        throw 'Windows ISO hash mismatch.'
    }
    $isoWasMounted = (Get-DiskImage -ImagePath $iso).Attached
    if (-not $isoWasMounted) { Mount-DiskImage -ImagePath $iso -StorageType ISO | Out-Null }
    try {
        $isoVolume = Get-DiskImage -ImagePath $iso | Get-Volume
        if (-not $isoVolume.DriveLetter) { throw 'Windows ISO mount lacks a drive letter.' }
        $wim = Join-Path "$($isoVolume.DriveLetter):\" 'sources\install.wim'
        $image = @(Get-WindowsImage -ImagePath $wim)
        $image | Format-Table ImageIndex,ImageName
        $lt = @($image | Where-Object ImageName -eq 'Windows 11 Enterprise LTSC Evaluation')
        if ($lt.Count -ne 1) { throw 'Expected exactly one Enterprise LTSC image.' }
        New-VHD -Path $vhd -SizeBytes 80GB -Dynamic | Out-Null
        $mounted = Mount-VHD -Path $vhd -NoDriveLetter -Passthru
        try {
            $disk = $mounted | Get-Disk
            if ($mounted.Path -ne $vhd -or $disk.IsBoot -or $disk.IsSystem -or
                $disk.PartitionStyle -ne 'RAW' -or $disk.Size -ne 80GB) { throw 'Unexpected disk identity.' }
            Initialize-Disk -Number $disk.Number -PartitionStyle GPT
            $esp = New-Partition -DiskNumber $disk.Number -Size 260MB -GptType '{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}' -AssignDriveLetter
            $esp | Format-Volume -FileSystem FAT32 -NewFileSystemLabel 'ELISHQEFI' -Confirm:$false | Out-Null
            New-Partition -DiskNumber $disk.Number -Size 16MB -GptType '{E3C9E316-0B5C-4DB8-817D-F92DF00215AE}' | Out-Null
            $system = New-Partition -DiskNumber $disk.Number -UseMaximumSize -AssignDriveLetter
            $system | Format-Volume -FileSystem NTFS -NewFileSystemLabel 'ELISHQWIN' -Confirm:$false | Out-Null
            $espLetter = (Get-Partition -DiskNumber $disk.Number -PartitionNumber $esp.PartitionNumber).DriveLetter
            $winLetter = (Get-Partition -DiskNumber $disk.Number -PartitionNumber $system.PartitionNumber).DriveLetter
            if ($espLetter -notmatch '^[A-Z]$' -or $winLetter -notmatch '^[A-Z]$' -or
                "${espLetter}:" -eq $env:SystemDrive -or "${winLetter}:" -eq $env:SystemDrive -or $winLetter -eq $espLetter) {
                throw 'Unexpected guest mount points.'
            }
            $espPath = "${espLetter}:\"
            $winPath = "${winLetter}:\"
            & dism.exe /Apply-Image "/ImageFile:$wim" "/Index:$($lt[0].ImageIndex)" "/ApplyDir:$winPath" /CheckIntegrity
            if ($LASTEXITCODE) { throw "DISM apply failed: $LASTEXITCODE" }
            $guest = Join-Path $winPath 'ElishQemuSmoke'
            New-Item -ItemType Directory -Path $guest | Out-Null
            foreach ($entry in @('package', 'Guest-PciSmoke.ps1', 'Run-PciSmoke.cmd')) {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $entry) -Destination $guest -Recurse
            }
            $panther = Join-Path $winPath 'Windows\Panther'
            New-Item -ItemType Directory -Path $panther -Force | Out-Null
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Unattend.xml') -Destination (Join-Path $panther 'Unattend.xml') -Force
            & bcdboot.exe (Join-Path $winPath 'Windows') /s "${espLetter}:" /f UEFI
            if ($LASTEXITCODE) { throw "Guest BCDBoot failed: $LASTEXITCODE" }
            $store = Join-Path $espPath 'EFI\Microsoft\Boot\BCD'
            if (-not (Test-Path -LiteralPath $store)) { throw 'Guest BCD store missing.' }
            foreach ($command in @('/set {default} testsigning on', '/set {default} debug on', '/dbgsettings serial debugport:1 baudrate:115200')) {
                & bcdedit.exe /store $store ($command -split ' ')
                if ($LASTEXITCODE) { throw "Guest BCDEdit failed: $LASTEXITCODE ($command)" }
            }
            & bcdedit.exe /store $store /enum all
        } finally {
            Dismount-VHD -Path $vhd
        }
    } finally {
        if (-not $isoWasMounted) { Dismount-DiskImage -ImagePath $iso | Out-Null }
    }
    if ($NativeQemu) {
        $qcow = Join-Path $PSScriptRoot "$diskName.qcow2"
        if (Test-Path -LiteralPath $qcow) { throw 'QEMU-native destination already exists.' }
        $imageTool = Join-Path $PSScriptRoot 'runtime\qemu-img.exe'
        & $imageTool convert -f vhdx -O qcow2 $vhd $qcow
        if ($LASTEXITCODE) { throw "QEMU disk conversion failed: $LASTEXITCODE" }
        & $imageTool check -f qcow2 $qcow
        if ($LASTEXITCODE) { throw "QEMU disk integrity check failed: $LASTEXITCODE" }
        Write-Output 'QEMU_QCOW2_READY'
    }
    Write-Output 'QEMU_GUEST_DISK_READY'
} finally {
    Stop-Transcript | Out-Null
}
