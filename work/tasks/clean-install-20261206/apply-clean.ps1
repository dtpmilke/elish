$ErrorActionPreference = 'Stop'
$taskRoot = 'C:\elish-pc\work\tasks\clean-install-20261206'
$log = Join-Path $taskRoot 'apply-clean.log'
Start-Transcript -Path $log -Force | Out-Null

try {
    $disk = Get-Disk -Number 4
    if ($disk.BusType -ne 'USB' -or $disk.Size -ne 125501964288) {
        throw "STOP: unexpected mass-storage disk: BusType=$($disk.BusType) Size=$($disk.Size)"
    }

    $winPart = Get-Partition -DiskNumber 4 -PartitionNumber 36
    $espPart = Get-Partition -DiskNumber 4 -PartitionNumber 35
    if ($winPart.Size -ne 70472675328 -or $espPart.Size -ne 1073741824) {
        throw "STOP: unexpected target partition sizes: win=$($winPart.Size) esp=$($espPart.Size)"
    }

    $winVol = Get-Volume -DriveLetter G
    if ($winVol.Size -ne 70472671232) {
        throw "STOP: G: is not the expected Windows volume: Size=$($winVol.Size)"
    }

    $isoVol = Get-Volume | Where-Object {
        $_.FileSystem -eq 'UDF' -and $_.DriveLetter -and (Test-Path -LiteralPath ("$($_.DriveLetter):\sources\install.wim"))
    } | Select-Object -First 1
    if (-not $isoVol) { throw 'STOP: official ISO with sources\install.wim not mounted' }
    $wim = "$($isoVol.DriveLetter):\sources\install.wim"

    $xVol = Get-Volume -DriveLetter X -ErrorAction SilentlyContinue
    if ($xVol) {
        $xPart = Get-Partition -DriveLetter X
        if ($xPart.DiskNumber -ne 4 -or $xPart.PartitionNumber -ne 35) {
            throw 'STOP: X: is occupied by a different partition'
        }
    } else {
        Set-Partition -DiskNumber 4 -PartitionNumber 35 -NewDriveLetter X
    }
    Start-Sleep -Seconds 2

    $espBackup = Join-Path $taskRoot 'esp-before-clean'
    New-Item -ItemType Directory -Force -Path $espBackup | Out-Null
    & robocopy.exe 'X:\' $espBackup /E /COPY:DAT /R:0 /W:0 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -gt 7) { throw "ESP backup failed: rc=$LASTEXITCODE" }

    Write-Output "TARGET_DISK_OK disk=4 win=36 esp=35 source=$wim"
    Format-Volume -DriveLetter G -FileSystem NTFS -NewFileSystemLabel 'Windows' -Force -Confirm:$false | Out-Null

    & dism.exe /Apply-Image /ImageFile:$wim /Index:3 /ApplyDir:G:\
    if ($LASTEXITCODE -ne 0) { throw "DISM Apply-Image failed: rc=$LASTEXITCODE" }

    $driverRoot = Join-Path $taskRoot 'driver-backup'
    & dism.exe /Image:G:\ /Add-Driver /Driver:$driverRoot /Recurse
    if ($LASTEXITCODE -ne 0) { throw "DISM Add-Driver failed: rc=$LASTEXITCODE" }

    & bcdboot.exe 'G:\Windows' /s 'X:' /f UEFI /v
    if ($LASTEXITCODE -ne 0) { throw "BCDBOOT failed: rc=$LASTEXITCODE" }

    & bcdedit.exe /store 'X:\EFI\Microsoft\Boot\BCD' /set '{default}' testsigning on
    & bcdedit.exe /store 'X:\EFI\Microsoft\Boot\BCD' /set '{default}' nointegritychecks on
    & bcdedit.exe /store 'X:\EFI\Microsoft\Boot\BCD' /set '{default}' recoveryenabled no

    Write-Output 'CLEAN_INSTALL_APPLY_OK'
}
finally {
    Stop-Transcript | Out-Null
}
