$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'offline-install.log'
$backup = Join-Path $PSScriptRoot ('SYSTEM-before-WifiStartup-{0:yyyyMMdd-HHmmss}.hiv' -f (Get-Date))
$package = 'C:\elish-pc\data\xe\elish-release\elish-drivers-1.1\wifi\elishpcie.sys'
$mount = "ElishWifiStartup_$PID"
$registry = [Microsoft.Win32.Registry]::LocalMachine
$registered = New-Object 'System.Collections.Generic.List[string]'
$created = New-Object 'System.Collections.Generic.List[string]'

function Register-OfflineService([string]$Path,[hashtable]$Values) {
    $probe = $registry.OpenSubKey($Path)
    if ($probe) { $probe.Dispose(); throw "Service already exists: $Path" }
    $key = $registry.CreateSubKey($Path)
    $registered.Add($Path)
    try {
        foreach ($entry in $Values.GetEnumerator()) {
            $kind = if ($entry.Value -is [int]) { 'DWord' } elseif ($entry.Value -is [string[]]) {
                'MultiString'
            } elseif ($entry.Key -eq 'ImagePath') { 'ExpandString' } else { 'String' }
            $key.SetValue($entry.Key,$entry.Value,$kind)
            $actual = $key.GetValue($entry.Key,$null,'DoNotExpandEnvironmentNames')
            if (($actual -join '|') -cne ($entry.Value -join '|')) { throw "Verification failed: $Path $($entry.Key)" }
        }
    } finally { $key.Dispose() }
}

Start-Transcript -LiteralPath $log -Force | Out-Null
try {
    $signature = Get-AuthenticodeSignature -FilePath $package
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Thumbprint -ne 'C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD') {
        throw "Unexpected PCIe helper signature: $($signature.Status)"
    }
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
    if ($volume.FileSystem -ne 'NTFS' -or $volume.FileSystemLabel -ne 'Windows') { throw 'Unexpected volume' }
    $windows = "$($part.DriveLetter):\Windows"
    $drivers = Join-Path $windows 'System32\drivers'
    $hive = Join-Path $windows 'System32\config\SYSTEM'
    $destination = Join-Path $windows 'elish-wifi-startup'
    if (Test-Path -LiteralPath $destination) { throw 'Wi-Fi startup directory already exists' }
    $files = @(
        @{Source=$package;Target=(Join-Path $drivers 'elishpcie.sys');Hash='E6C2AF1833F2ED13EA952EF04097F6DC215126D7B0396753E122235D5D3166D8'},
        @{Source=(Join-Path $PSScriptRoot 'ElishWifiStartup.exe');Target=(Join-Path $destination 'ElishWifiStartup.exe');Hash='65B6F040F5A269E08F9289414555C0F5C601F6756317916C82E496FE163AAB15'},
        @{Source=(Join-Path $PSScriptRoot 'retry.ps1');Target=(Join-Path $destination 'retry.ps1');Hash='D849B2F65405D81E064D312292A7E930FDBAACDD3F49B9DF7BFF4A41537B3AAA'}
    )
    foreach ($item in $files) {
        if ((Get-FileHash -LiteralPath $item.Source).Hash -ne $item.Hash) { throw 'Source hash mismatch' }
        if (Test-Path -LiteralPath $item.Target) { throw "Will not overwrite: $($item.Target)" }
    }
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive load failed' }
    $destinationCreated = $false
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
            foreach ($dependency in @('qcwlan','Winmgmt')) {
                $key = $registry.OpenSubKey("$control\Services\$dependency")
                if (-not $key) { throw "Missing service dependency: $dependency" }
                $key.Dispose()
            }
            Register-OfflineService "$control\Services\elishpcie" @{
                Type=1; Start=3; ErrorControl=1; Mode=0x20
                ImagePath='\SystemRoot\System32\drivers\elishpcie.sys'
                DisplayName='Elish QCA6390 PCIe power-cycle helper'
            }
            Register-OfflineService "$control\Services\ElishWifiStartup" @{
                Type=16; Start=2; ErrorControl=1; ObjectName='LocalSystem'
                ImagePath='"%SystemRoot%\elish-wifi-startup\ElishWifiStartup.exe"'
                DisplayName='Elish Wi-Fi startup recovery'
                DependOnService=[string[]]@('Winmgmt')
            }
            "CONTROLSET=$id AUTO_START=ElishWifiStartup DEMAND_START=elishpcie"
        }
        New-Item -ItemType Directory -Path $destination | Out-Null
        $destinationCreated = $true
        foreach ($item in $files) {
            $created.Add($item.Target)
            $inputFile = [IO.File]::OpenRead($item.Source)
            try {
                $outputFile = [IO.FileStream]::new($item.Target,'CreateNew','Write','None',65536,'WriteThrough')
                try { $inputFile.CopyTo($outputFile); $outputFile.Flush($true) }
                finally { $outputFile.Dispose() }
            } finally { $inputFile.Dispose() }
            if ((Get-FileHash -LiteralPath $item.Target).Hash -ne $item.Hash) { throw 'Deployed file hash mismatch' }
            "COPIED $($item.Target) $($item.Hash)"
        }
    } catch {
        for ($i=$registered.Count-1; $i -ge 0; $i--) { $registry.DeleteSubKeyTree($registered[$i],$false) }
        foreach ($path in $created) { if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path } }
        if ($destinationCreated) { Remove-Item -LiteralPath $destination }
        throw
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive unload failed' }
    }
    $hiveHash = (Get-FileHash -LiteralPath $hive).Hash
    "WIFI_SYSTEM_SHA256=$hiveHash"
    & mountvol.exe "$($part.DriveLetter):" /P
    if ($LASTEXITCODE -ne 0) { throw 'Files were written but full Windows volume dismount failed' }
    'WIFI_STARTUP_DISMOUNTED_VERIFY_WITH_ADB'
} catch {
    "WIFI_STARTUP_INSTALL_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
