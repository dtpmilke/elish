$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'install-wifi.log'
$backup = Join-Path $PSScriptRoot ('SYSTEM-before-wifi-{0:yyyyMMdd-HHmmss}.hiv' -f (Get-Date))
$firmware = 'C:\elish-pc\data\xe\elish-wifi\fw-qca6390'
$targetId = 'VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01'
$mount = "ElishOfflineWifi_$PID"
$registry = [Microsoft.Win32.Registry]::LocalMachine
$restores = New-Object 'System.Collections.Generic.List[object]'
$written = New-Object 'System.Collections.Generic.List[string]'

function Set-VerifiedValue([string]$Path,[string]$Name,[object]$Value,[string]$Kind) {
    $key = $registry.OpenSubKey($Path,$true)
    if (-not $key) { throw "Missing Wi-Fi registry key: $Path" }
    try {
        $existed = $Name -in $key.GetValueNames()
        $old = if ($existed) { $key.GetValue($Name,$null,'DoNotExpandEnvironmentNames') }
        $oldKind = if ($existed) { $key.GetValueKind($Name) }
        $restores.Add(@{Path=$Path;Name=$Name;Exists=$existed;Value=$old;Kind=$oldKind})
        $key.SetValue($Name,$Value,$Kind)
        if ($key.GetValue($Name) -ne $Value) { throw "Wi-Fi value verification failed: $Name" }
    } finally { $key.Dispose() }
}

Start-Transcript -LiteralPath $log -Force | Out-Null
try {
    $disks = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disks.Count -ne 1 -or $disks[0].IsOffline -or $disks[0].IsReadOnly) { throw 'Expected one writable tablet disk' }
    $part = Get-Partition -DiskNumber $disks[0].Number -PartitionNumber 36
    if ($part.Size -ne 70472675328 -or $part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}' -or
        $part.DriveLetter -notmatch '^[A-Z]$') { throw 'Unexpected Windows partition' }
    $windows = "$($part.DriveLetter):\Windows"
    $drivers = Join-Path $windows 'System32\drivers'
    $hive = Join-Path $windows 'System32\config\SYSTEM'
    if ((Get-FileHash (Join-Path $drivers 'qcwlan6800sc81.sys')).Hash -ne
        'BDDFE53FEFB499AC92D0D7962CE4DD07A1760B992C587E4F3BF7D55B5ED0CB5E') { throw 'Unexpected installed Wi-Fi driver' }
    if ((Get-FileHash (Join-Path $drivers 'm3.bin') -Algorithm SHA1).Hash -ne
        '664FE757F7B154A1EE4C676ABCF6112C0F0DD06E') { throw 'Unexpected installed Wi-Fi m3 firmware' }
    $files = @(
        @{Source='amss20.bin';Target='andfw20.mbn';Hash='72FA5CE05B294693FFB92D836CF1F79BF0D8F247'},
        @{Source='bd_k81a.elf';Target='bdwlan.eff';Hash='29D2C64E10CC123312092DB39985BCB48867EF20'}
    )
    foreach ($item in $files) {
        if ((Get-FileHash (Join-Path $firmware $item.Source) -Algorithm SHA1).Hash -ne $item.Hash) {
            throw "Wi-Fi firmware source mismatch: $($item.Source)"
        }
    }
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive load failed' }
    try {
        & reg.exe save "HKLM\$mount" $backup
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM backup failed' }
        "SYSTEM_BACKUP=$backup"
        $select = $registry.OpenSubKey("$mount\Select")
        try { $ids = @($select.GetValue('Default'),$select.GetValue('Current')) | Where-Object { $_ -gt 0 } | Sort-Object -Unique }
        finally { $select.Dispose() }
        if (-not $ids) { throw 'No Windows control set found' }
        foreach ($id in $ids) {
            $control = "$mount\ControlSet{0:D3}" -f $id
            $enumPath = "$control\Enum\PCI\$targetId"
            $enumKey = $registry.OpenSubKey($enumPath)
            if (-not $enumKey) { throw 'QCA6390 is not present in the Windows device tree' }
            try { $instances = @($enumKey.GetSubKeyNames()) } finally { $enumKey.Dispose() }
            if ($instances.Count -ne 1) { throw 'QCA6390 instance is ambiguous' }
            $device = $registry.OpenSubKey("$enumPath\$($instances[0])")
            try { $class = $device.GetValue('Driver'); $service = $device.GetValue('Service') } finally { $device.Dispose() }
            if ($service -ne 'qcwlan' -or $class -notmatch '^\{4d36e972-e325-11ce-bfc1-08002be10318\}\\\d{4}$') {
                throw 'Expected configured Qualcomm network adapter'
            }
            $classPath = "$control\Control\Class\$class"
            Set-VerifiedValue $classPath FWFileName 'andfw.mbn' String
            foreach ($path in @($classPath,"$control\Services\qcwlan\Parameters")) {
                Set-VerifiedValue $path DoColdCalibration 1 DWord
                Set-VerifiedValue $path EnableFirmwareLargeMemoryBlock 1 DWord
            }
            "WIFI_BINDING=$targetId $class"
        }
        foreach ($item in $files) {
            $dst = Join-Path $drivers $item.Target
            if (-not (Test-Path -LiteralPath $dst)) {
                $written.Add($dst)
                Copy-Item -LiteralPath (Join-Path $firmware $item.Source) -Destination $dst
            }
            if ((Get-FileHash -LiteralPath $dst -Algorithm SHA1).Hash -ne $item.Hash) {
                throw "Wi-Fi target firmware mismatch: $($item.Target)"
            }
            "FIRMWARE_VERIFIED $($item.Target) $($item.Hash)"
        }
    } catch {
        for ($i=$restores.Count-1; $i -ge 0; $i--) {
            $change = $restores[$i]
            $key = $registry.OpenSubKey($change.Path,$true)
            try {
                if ($change.Exists) { $key.SetValue($change.Name,$change.Value,$change.Kind) }
                else { $key.DeleteValue($change.Name,$false) }
            } finally { $key.Dispose() }
        }
        foreach ($path in $written) { if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path } }
        throw
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive unload failed' }
    }
    'WIFI_CONFIGURED_RUNTIME_PENDING'
} catch {
    "WIFI_CONFIG_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
