$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$stage = 'C:\Games\NFSU-install-20261125'
$task = 'elish-NFSU-install-20261125'
if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) { throw 'Installer task already exists' }
$expected = @(
    '7F74C65AEB5BEFF4FB488A83819ABC33A3BC936D9783184EA1D0BF537AF07B5B',
    '36555A9EC8776B7A3470A70CE1EA5B73681EFCD03A63C6E5507D4A1A39B165B9'
)
foreach ($i in 1,2) {
    $file = Join-Path $stage "nfsu-disc$i-install.iso"
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected[$i-1]) { throw "ISO $i mismatch" }
}
if ((Get-FileHash -LiteralPath "$stage\NFSUnderground.WidescreenFix.zip").Hash -ne 'C4EA2A23CAA5F34F52AFD35A8A1E4DA58A439EAFE45DC605CEAA6685FC7E69B9') { throw 'Widescreen archive mismatch' }
$letters = @{}
foreach ($i in 1,2) {
    $file = Join-Path $stage "nfsu-disc$i-install.iso"
    $image = Get-DiskImage -ImagePath $file
    if (-not $image.Attached) { $image = Mount-DiskImage -ImagePath $file -StorageType ISO -Access ReadOnly -PassThru }
    $volume = @($image | Get-Volume)
    if ($volume.Count -ne 1 -or $volume[0].FileSystemLabel -ne "NFSUDISK$i" -or -not $volume[0].DriveLetter) {
        throw "Unexpected image volume $i"
    }
    $letters[$i] = "$($volume[0].DriveLetter):\"
    "DISC_${i}=$($letters[$i])"
}
$setup = Join-Path $letters[1] 'SETUP.EXE'
if (-not (Test-Path -LiteralPath $setup -PathType Leaf)) { throw 'Original SETUP.EXE not found' }
$action = New-ScheduledTaskAction -Execute $setup -WorkingDirectory $letters[1]
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings | Out-Null
Start-ScheduledTask -TaskName $task
Start-Sleep -Seconds 2
$state = Get-ScheduledTask -TaskName $task
$info = Get-ScheduledTaskInfo -TaskName $task
"SETUP_DISPATCHED STATE=$($state.State) LAST_RESULT=$($info.LastTaskResult)"
