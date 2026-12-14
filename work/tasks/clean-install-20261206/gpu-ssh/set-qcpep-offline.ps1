[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Enable','Rollback')][string]$Mode,
    [ValidatePattern('^ControlSet\d{3}$')][string]$RollbackControlSet,
    [switch]$UseVerifiedDriver,
    [string]$DriverRollbackDirectory
)

$ErrorActionPreference = 'Stop'
if ($Mode -eq 'Rollback' -and -not $RollbackControlSet) { throw 'Specify the control set recorded by the enable operation.' }
if ($Mode -eq 'Rollback' -and $UseVerifiedDriver -and -not $DriverRollbackDirectory) {
    throw 'Specify the verified original driver backup folder.'
}
$originalDriverHash = '698B8B7FB17F59640358E8B8F7244C244EC31EB6A57628BC44584FD368381178'
$patchedDriverHash = '167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648'
$driverRelative = 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
$patchedSource = 'C:\elish-pc\work\dev\signed\qcpep8250-lpi.sys'
function Copy-VerifiedDriver {
    param([string]$Source,[string]$Destination,[string]$Hash)
    if ((Get-FileHash -LiteralPath $Source).Hash -ne $Hash) { throw "Driver source hash mismatch: $Source" }
    if ((Split-Path -Leaf $Source) -ne (Split-Path -Leaf $Destination)) { throw 'Driver filenames disagree.' }
    & robocopy.exe (Split-Path -Parent $Source) (Split-Path -Parent $Destination) (Split-Path -Leaf $Source) /B /COPY:DAT /IS /IT /R:0 /W:0 /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw "Driver copy failed with Robocopy code $LASTEXITCODE." }
    if ((Get-FileHash -LiteralPath $Destination).Hash -ne $Hash) { throw "Driver destination hash mismatch: $Destination" }
}
$run = Join-Path $PSScriptRoot ('qcpep-{0}-{1:yyyyMMdd-HHmmssfff}' -f $Mode,(Get-Date))
New-Item -ItemType Directory -Path $run | Out-Null
Start-Transcript -LiteralPath (Join-Path $run 'operation.txt') | Out-Null

$added = $false
$loaded = $false
$registry = $null
$parameters = $null
$target = $null
$mount = "ELISH_QCPEP_$PID"
try {
    $disks = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disks.Count -ne 1) { throw 'Expected exactly one Xiaomi tablet in USB Mass Storage.' }
    $part = Get-Partition -DiskNumber $disks[0].Number -PartitionNumber 36
    if ($part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}' -or $part.Size -ne 70472675328) {
        throw 'Tablet Windows partition identity does not match.'
    }
    if (-not [char]::IsLetter($part.DriveLetter)) {
        Add-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AssignDriveLetter
        $added = $true
        $part = Get-Partition -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber
    }
    $target = '{0}:\' -f $part.DriveLetter
    $volume = Get-Volume -DriveLetter $part.DriveLetter
    if ($volume.FileSystem -ne 'NTFS') { throw 'Expected NTFS on the Windows partition.' }
    Write-Output "WINDOWS_VOLUME=$target FREE_BYTES=$($volume.SizeRemaining)"
    $config = Join-Path $target 'Windows\System32\config'
    $driver = Join-Path (Join-Path $target 'Windows') $driverRelative
    $hive = Join-Path $config 'SYSTEM'
    $original = Join-Path $run 'backup'
    $verify = Join-Path $run 'verify'
    New-Item -ItemType Directory -Path $original,$verify | Out-Null
    $manifest = foreach ($name in 'SYSTEM','SYSTEM.LOG1','SYSTEM.LOG2') {
        $source = Join-Path $config $name
        if ($name -ne 'SYSTEM' -and -not (Test-Path -LiteralPath $source)) { continue }
        $copy = Join-Path $original $name
        Copy-Item -LiteralPath $source -Destination $copy
        $hash = (Get-FileHash -LiteralPath $copy).Hash
        if ((Get-FileHash -LiteralPath $source).Hash -ne $hash) { throw "Backup verification failed for $name." }
        Copy-Item -LiteralPath $copy -Destination $verify
        [pscustomobject]@{File=$name; SHA256=$hash}
    }
    $manifest | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'sha256.json') -Encoding UTF8
    $copyMount = "${mount}_VERIFY"
    & reg.exe load "HKLM\$copyMount" (Join-Path $verify 'SYSTEM')
    if ($LASTEXITCODE) { throw 'The verification copy of SYSTEM could not be loaded.' }
    try {
        $sel = Get-ItemProperty -LiteralPath "Registry::HKEY_LOCAL_MACHINE\$copyMount\Select"
        $control = if ($Mode -eq 'Rollback') { $RollbackControlSet } else { 'ControlSet{0:D3}' -f [int]$sel.Default }
        $copiedStart = (Get-ItemProperty -LiteralPath "Registry::HKEY_LOCAL_MACHINE\$copyMount\$control\Services\qcpep" -Name Start).Start
        Write-Output "BACKUP_VERIFIED=$original CONTROL_SET=$control QCPEP_START=$copiedStart"
        if ($UseVerifiedDriver) {
            $savedService = "Registry::HKEY_LOCAL_MACHINE\$copyMount\$control\Services\qcpep"
            if ((Get-ItemProperty -LiteralPath $savedService -Name ImagePath).ImagePath -ne $driverRelative) {
                throw 'Expected Qualcomm DriverStore service path does not match the offline hive.'
            }
            $savedParams = Get-ItemProperty -LiteralPath "$savedService\Parameters"
            $savedEpm = $savedParams.EnableProcessorManagement
            if ($Mode -eq 'Enable' -and ($savedParams.EnableACPILPIPEP -ne 1 -or $savedParams.DisableSystemLPM -ne 0)) {
                throw 'The verified LPI and system power policy does not match the saved hive.'
            }
            $enum = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("$copyMount\$control\Enum\ACPI\QCOM2519")
            if ($enum) {
                try {
                    foreach ($instance in $enum.GetSubKeyNames()) {
                        $settings = $enum.OpenSubKey("$instance\Device Parameters\Parameters")
                        if (-not $settings) { continue }
                        try {
                            if ($Mode -eq 'Enable' -and $settings.GetValue('EnableProcessorManagement',0) -ne 0) {
                                throw 'A conflicting per-device processor-management override exists.'
                            }
                        } finally {
                            $settings.Dispose()
                        }
                    }
                } finally {
                    $enum.Dispose()
                }
            }
            Write-Output "QCPEP_EPM_BACKUP=$savedEpm"
        }
    } finally {
        & reg.exe unload "HKLM\$copyMount"
        if ($LASTEXITCODE) { throw 'Could not unload the verification copy of SYSTEM.' }
    }
    $expected = if ($Mode -eq 'Enable') { 4 } else { 0 }
    $desired = if ($Mode -eq 'Enable') { 0 } else { 4 }
    if (-not $UseVerifiedDriver -and $copiedStart -eq $desired) {
        Write-Output "ALREADY_SET=$desired"
        return
    }
    if ($copiedStart -ne $expected -and -not ($UseVerifiedDriver -and $Mode -eq 'Rollback' -and $copiedStart -eq 4)) {
        throw "Unexpected qcpep Start value $copiedStart."
    }

    if ($UseVerifiedDriver) {
        $check = Get-Item -LiteralPath $driver -Force
        $windowsRoot = (Resolve-Path -LiteralPath (Join-Path $target 'Windows')).Path
        if (-not $check.FullName.StartsWith("$windowsRoot\", [StringComparison]::OrdinalIgnoreCase)) { throw 'Driver path escaped Windows.' }
        for ($entry = $check; $entry -and $entry.FullName.Length -ge $windowsRoot.Length; $entry = $(if ($entry -is [IO.FileInfo]) { $entry.Directory } else { $entry.Parent })) {
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point: $($entry.FullName)" }
        }
        $installedHash = (Get-FileHash -LiteralPath $driver).Hash
        if ($Mode -eq 'Enable') {
            if ($installedHash -ne $originalDriverHash -or $savedEpm -ne 1) { throw 'The verified clean-install source state has changed.' }
            $sig = Get-AuthenticodeSignature -LiteralPath $patchedSource
            if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne 'C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD' -or (Get-FileHash -LiteralPath $patchedSource).Hash -ne $patchedDriverHash) {
                throw 'The verified patched driver signature or hash did not match.'
            }
            $backupDriver = Join-Path $original 'qcpep8250.sys'
            Copy-Item -LiteralPath $driver -Destination $backupDriver
            if ((Get-FileHash -LiteralPath $backupDriver).Hash -ne $originalDriverHash) { throw 'Original driver backup did not verify.' }
            $staging = Join-Path $run 'patched'
            New-Item -ItemType Directory -Path $staging | Out-Null
            $newDriver = Join-Path $staging 'qcpep8250.sys'
            Copy-Item -LiteralPath $patchedSource -Destination $newDriver
            "ORIGINAL_DRIVER_BACKUP=$backupDriver"
        } else {
            $backupDriver = Join-Path $DriverRollbackDirectory 'qcpep8250.sys'
            if ((Get-FileHash -LiteralPath $backupDriver).Hash -ne $originalDriverHash) { throw 'The selected rollback driver does not match the original.' }
        }
    }

    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE) { throw 'Could not load the tablet SYSTEM hive.' }
    $loaded = $true
    $liveSelect = Get-ItemProperty -LiteralPath "Registry::HKEY_LOCAL_MACHINE\$mount\Select"
    if ($Mode -eq 'Enable' -and ('ControlSet{0:D3}' -f [int]$liveSelect.Default) -ne $control) { throw 'Default control set changed.' }
    $registry = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("$mount\$control\Services\qcpep",$true)
    if (-not $registry -or $registry.GetValue('Start') -ne $copiedStart) { throw 'The source value changed since backup.' }
    if ($UseVerifiedDriver) {
        $parameters = $registry.OpenSubKey('Parameters',$true)
        if (-not $parameters -or $parameters.GetValue('EnableProcessorManagement') -ne $savedEpm) { throw 'PEP parameters changed since backup.' }
        if ($Mode -eq 'Rollback') {
            $registry.SetValue('Start',4,[Microsoft.Win32.RegistryValueKind]::DWord)
            $registry.Flush()
            if ($installedHash -ne $originalDriverHash) { Copy-VerifiedDriver $backupDriver $driver $originalDriverHash }
            $parameters.SetValue('EnableProcessorManagement',1,[Microsoft.Win32.RegistryValueKind]::DWord)
            $parameters.Flush()
        } else {
            try {
                Copy-VerifiedDriver $newDriver $driver $patchedDriverHash
                $parameters.SetValue('EnableProcessorManagement',0,[Microsoft.Win32.RegistryValueKind]::DWord)
                $parameters.Flush()
                if ($parameters.GetValue('EnableProcessorManagement') -ne 0) { throw 'PEP parameter readback failed.' }
                $registry.SetValue('Start',0,[Microsoft.Win32.RegistryValueKind]::DWord)
                $registry.Flush()
                if ($registry.GetValue('Start') -ne 0) { throw 'Could not verify Boot Start.' }
            } catch {
                $registry.SetValue('Start',4,[Microsoft.Win32.RegistryValueKind]::DWord)
                $parameters.SetValue('EnableProcessorManagement',$savedEpm,[Microsoft.Win32.RegistryValueKind]::DWord)
                $registry.Flush()
                $parameters.Flush()
                Copy-VerifiedDriver $backupDriver $driver $originalDriverHash
                throw
            }
        }
        "QCPEP_EPM=$($parameters.GetValue('EnableProcessorManagement'))"
        "QCPEP_DRIVER_SHA256=$((Get-FileHash -LiteralPath $driver).Hash)"
    } else {
        $registry.SetValue('Start',$desired,[Microsoft.Win32.RegistryValueKind]::DWord)
    }
    $registry.Flush()
    if ($registry.GetValue('Start') -ne $desired) { throw 'Failed to confirm the new qcpep Start value.' }
    Write-Output "QCPEP_START=$copiedStart->$desired"
} finally {
    if ($parameters) { $parameters.Dispose() }
    if ($registry) { $registry.Dispose() }
    try {
        if ($loaded) {
            & reg.exe unload "HKLM\$mount"
            if ($LASTEXITCODE) { throw 'Could not unload SYSTEM. Keep Mass Storage connected.' }
        }
        if ($added -and $target) {
            Remove-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AccessPath $target
        }
    } finally {
        Stop-Transcript | Out-Null
    }
}
