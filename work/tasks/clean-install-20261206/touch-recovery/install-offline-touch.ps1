$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'install-touch-verified.log'
$backup = Join-Path $PSScriptRoot ('SYSTEM-before-touch-{0:yyyyMMdd-HHmmss}.hiv' -f (Get-Date))
$package = 'C:\elish-pc\data\xe\elish-release\elish-drivers-1.1\touch\nvtbb.sys'
$hash = 'F7A67612EF4EBF45CA0EB9F056335AFBFB909DA1EA263E9472D53A7330A2003E'
$mount = "ElishOfflineTouch_$PID"
$registry = [Microsoft.Win32.Registry]::LocalMachine
$hid = '{745a17a0-74d3-11d0-b6fe-00a0c90f57da}'
$name = 'Novatek NT36523 touch (bit-bang SPI)'
$keysCreated = New-Object 'System.Collections.Generic.List[string]'

function New-VerifiedRegistryKey([string]$Path,[hashtable]$Values) {
    $probe = $registry.OpenSubKey($Path)
    if ($probe) { $probe.Dispose(); throw "Key already exists: $Path" }
    $key = $registry.CreateSubKey($Path)
    if (-not $key) { throw "Cannot create $Path" }
    $keysCreated.Add($Path)
    try {
        foreach ($entry in $Values.GetEnumerator()) {
            $kind = if ($entry.Value -is [int]) { 'DWord' } elseif ($entry.Value -is [string[]]) {
                'MultiString'
            } elseif ($entry.Key -eq 'ImagePath') { 'ExpandString' } else { 'String' }
            $key.SetValue($entry.Key,$entry.Value,$kind)
            $actual = $key.GetValue($entry.Key,$null,'DoNotExpandEnvironmentNames')
            if (($actual -join '|') -cne ($entry.Value -join '|') -or $key.GetValueKind($entry.Key).ToString() -ne $kind) {
                throw "Failed verification: $Path $($entry.Key)"
            }
        }
    } finally { $key.Dispose() }
}

Start-Transcript -LiteralPath $log -Force | Out-Null
try {
    if ((Get-FileHash -LiteralPath $package).Hash -ne $hash) { throw 'Driver SHA256 mismatch' }
    'Driver bytes match the signed package verified on the host'
    $disk = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disk.Count -ne 1 -or $disk[0].IsOffline -or $disk[0].IsReadOnly) { throw 'Expected one writable tablet disk' }
    $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    if ($part.Size -ne 70472675328 -or $part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}') {
        throw 'Unexpected Windows partition identity'
    }
    if ($part.DriveLetter -notmatch '^[A-Z]$') {
        $part | Add-PartitionAccessPath -AssignDriveLetter
        $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    }
    if ($part.DriveLetter -notmatch '^[A-Z]$') { throw 'Windows volume has no drive letter' }
    $volume = Get-Volume -DriveLetter $part.DriveLetter
    if ($volume.FileSystem -ne 'NTFS' -or $volume.FileSystemLabel -ne 'Windows') { throw 'Unexpected Windows volume' }
    $windows = "$($part.DriveLetter):\Windows"
    $hive = Join-Path $windows 'System32\config\SYSTEM'
    $driver = Join-Path $windows 'System32\drivers\nvtbb.sys'
    if (Test-Path -LiteralPath $driver) { throw 'Existing touch driver found; inspect instead of replacing it' }
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive load failed' }
    $copyStarted = $false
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
            $classPath = "$control\Control\Class\$hid"
            $class = $registry.OpenSubKey($classPath)
            if (-not $class) { throw 'HID class missing' }
            try { $existing = @($class.GetSubKeyNames()) } finally { $class.Dispose() }
            $index = 1..998 | ForEach-Object { '{0:D4}' -f $_ } | Where-Object { $_ -notin $existing } | Select-Object -First 1
            if (-not $index) { throw 'No available HID class instance' }
            New-VerifiedRegistryKey "$control\Services\nvtbb" @{
                Type=1; Start=3; ErrorControl=1; Panel=1; DisplayName=$name
                ImagePath='\SystemRoot\System32\drivers\nvtbb.sys'
            }
            New-VerifiedRegistryKey "$classPath\$index" @{
                DriverDesc=$name; ProviderName='elish'; DriverVersion='1.0.0.0'
                DriverDate='10-31-2026'; InfPath='nvtbb.inf'; InfSection='nvtbb'; MatchingDeviceId='ROOT\NVTBB'
            }
            New-VerifiedRegistryKey "$control\Enum\ROOT\NVTBB\0000" @{
                HardwareID=[string[]]@('ROOT\NVTBB'); Service='nvtbb'; UpperFilters=[string[]]@('mshidkmdf')
                ClassGUID=$hid; Class='HIDClass'; ConfigFlags=0; Capabilities=0
                DeviceDesc=$name; Mfg='Novatek'; Driver="$hid\$index"
            }
            "CONTROLSET=$id PANEL=1 CLASS_INSTANCE=$index"
        }
        $copyStarted = $true
        Copy-Item -LiteralPath $package -Destination $driver
        if ((Get-FileHash -LiteralPath $driver).Hash -ne $hash) { throw 'Installed file hash mismatch' }
    } catch {
        for ($i=$keysCreated.Count-1; $i -ge 0; $i--) { $registry.DeleteSubKeyTree($keysCreated[$i],$false) }
        if ($copyStarted -and (Test-Path -LiteralPath $driver)) { Remove-Item -LiteralPath $driver }
        throw
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive unload failed' }
    }
    "TOUCH_INSTALLED SHA256=$hash"
} catch {
    "TOUCH_INSTALL_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
