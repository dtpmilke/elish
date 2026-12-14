[CmdletBinding()]
param(
    [ValidateSet('192.0.2.1', '192.0.2.1', '192.0.2.1')]
    [string]$Address = '192.0.2.1',
    [string]$PlatformToolsPath,
    [ValidateRange(5, 600)]
    [int]$TransitionTimeoutSeconds = 150,
    [ValidateRange(5, 900)]
    [int]$WindowsTimeoutSeconds = 240,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$bootScript = Join-Path $root 'work/tasks/towin-20261203/boot-windows.ps1'
if (!$PlatformToolsPath) {
    $package = 'Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools'
    $profileLocal = Join-Path ([Environment]::GetFolderPath('UserProfile')) 'AppData/Local'
    $PlatformToolsPath = @(
        (Join-Path $env:LOCALAPPDATA $package)
        (Join-Path $profileLocal $package)
        (Join-Path $profileLocal 'Android/Sdk/platform-tools')
    ) | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'adb.exe') -PathType Leaf } | Select-Object -First 1
}
if (!$PlatformToolsPath) { throw 'Platform Tools not found. Pass -PlatformToolsPath.' }
$adb = Join-Path $PlatformToolsPath 'adb.exe'
$fastboot = Join-Path $PlatformToolsPath 'fastboot.exe'
if (!(Test-Path -LiteralPath $adb -PathType Leaf)) { throw "ADB not found: $adb" }
& $bootScript -CheckOnly -PlatformToolsPath $PlatformToolsPath
if ($CheckOnly) { return }

$serial = 'ELISH_SERIAL'
$addresses = @(@($Address, '192.0.2.1', '192.0.2.1', '192.0.2.1') | Select-Object -Unique)
$sshOptions = @(
    '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=3',
    '-o', 'HostKeyAlias=192.0.2.1', '-o', "UserKnownHostsFile=$root/secrets/known_hosts.elish",
    '-i', "$root/secrets/elish_ed25519"
)
$readBoot = @'
$ErrorActionPreference = 'Stop'
$event = Get-WinEvent -FilterHashtable @{
    LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 12
} -MaxEvents 1 -ErrorAction Stop
$os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
'{0}|{1}|{2}' -f $env:COMPUTERNAME, $event.RecordId, $os.LastBootUpTime.ToString('o')
'@
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($readBoot))
$bootCommand = "powershell.exe -NoProfile -NonInteractive -EncodedCommand $encoded"

function Invoke-TabletSsh([string]$Ip, [string]$Command) {
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    $output = @(& ssh @sshOptions "user@$Ip" $Command 2>&1)
    @{ ExitCode = $LASTEXITCODE; Output = $output }
}

function Read-WindowsBoot([string]$Ip) {
    $result = Invoke-TabletSsh $Ip $bootCommand
    if ($result.ExitCode -ne 0) { return }
    foreach ($line in $result.Output) {
        if ("$line" -match '^REDACTED\|([1-9][0-9]*)\|([^\r\n]+)$') {
            return [pscustomobject]@{ Address = $Ip; RecordId = [long]$Matches[1]; LastBoot = $Matches[2] }
        }
    }
}

function Find-NewWindows([long]$OldRecordId, [string[]]$Candidates) {
    foreach ($ip in $Candidates) {
        $current = Read-WindowsBoot $ip
        if ($current -and $current.RecordId -gt $OldRecordId) { return $current }
    }
}

function Write-ConfirmedWindows($Boot) {
    "SSH_BACK_ONLINE=$($Boot.Address)"
    "WINDOWS_RESTART_VERIFIED RECORD_ID=$($Boot.RecordId) LAST_BOOT=$($Boot.LastBoot)"
}

$oldBoot = $null
foreach ($ip in $addresses) {
    $oldBoot = Read-WindowsBoot $ip
    if ($oldBoot) { break }
}
if (!$oldBoot) { throw 'Pre-restart SSH gate failed: Windows host or boot record unavailable' }
"WINDOWS_BEFORE_RESTART IP=$($oldBoot.Address) RECORD_ID=$($oldBoot.RecordId) LAST_BOOT=$($oldBoot.LastBoot)"

& $adb start-server | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'ADB server unavailable before restart' }
'SENDING_SHUTDOWN_R'
$shutdown = Invoke-TabletSsh $oldBoot.Address 'shutdown.exe /r /t 0'
if ($shutdown.ExitCode -eq 255) {
    'SHUTDOWN_TRANSPORT_LOST; observing tablet mode before taking the next step'
} elseif ($shutdown.ExitCode -ne 0) {
    throw "Windows restart command failed ($($shutdown.ExitCode)): $($shutdown.Output -join ' ')"
}

$transition = [Diagnostics.Stopwatch]::StartNew()
$requestedFastboot = $false
$bootSent = $false
$nextWindowsProbe = 0
while ($transition.Elapsed.TotalSeconds -lt $TransitionTimeoutSeconds) {
    $fastbootDevices = @(& $fastboot devices)
    if ($LASTEXITCODE -ne 0) { throw 'Fastboot enumeration failed during mode transition' }
    if ($fastbootDevices -match "^$serial\s+fastboot\s*$") {
        & $bootScript -PlatformToolsPath $PlatformToolsPath -TimeoutSeconds 12
        $bootSent = $true
        break
    }

    $state = @(& $adb -s $serial get-state 2>$null)
    if ($LASTEXITCODE -eq 0 -and ($state -join '').Trim() -eq 'device' -and !$requestedFastboot) {
        $properties = @(& $adb -s $serial shell 'getprop ro.product.device; getprop ro.serialno; getprop sys.boot_completed' |
            ForEach-Object { $_.Trim() })
        if ($LASTEXITCODE -eq 0 -and $properties.Count -ge 2) {
            if ($properties[0] -ne 'elish' -or $properties[1] -ne $serial) { throw 'Android identity mismatch during restart' }
            # ADB can become available during Android's late boot with
            # sys.boot_completed still at 0.  Identity is already verified,
            # so do not miss the bootloader handoff in that window.
            if ($properties.Count -ge 2) {
                $requestedFastboot = $true
                'ANDROID_CONFIRMED_REQUESTING_FASTBOOT'
                & $adb -s $serial reboot bootloader
                if ($LASTEXITCODE -ne 0) { 'ADB_REBOOT_NOT_ACKNOWLEDGED; waiting for confirmed Fastboot' }
            }
        }
    }
    if (!$requestedFastboot -and $transition.Elapsed.TotalSeconds -ge $nextWindowsProbe) {
        $directBoot = Find-NewWindows $oldBoot.RecordId $addresses
        if ($directBoot) {
            Write-ConfirmedWindows $directBoot
            return
        }
        $nextWindowsProbe = $transition.Elapsed.TotalSeconds + 8
    }
    Start-Sleep -Seconds 2
}
if (!$bootSent) { throw "Timed out waiting for Fastboot on $serial or a new Windows boot record" }

$waiting = [Diagnostics.Stopwatch]::StartNew()
while ($waiting.Elapsed.TotalSeconds -lt $WindowsTimeoutSeconds) {
    $fresh = Find-NewWindows $oldBoot.RecordId $addresses
    if ($fresh) {
        Write-ConfirmedWindows $fresh
        return
    }
    Start-Sleep -Seconds 4
}
throw "Fastboot accepted the temporary image; Windows did not confirm a new boot record within $WindowsTimeoutSeconds seconds"

