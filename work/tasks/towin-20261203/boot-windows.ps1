param(
    [ValidateRange(5, 600)]
    [int]$TimeoutSeconds = 120,
    [switch]$CheckOnly,
    [string]$PlatformToolsPath
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$wingetTools = 'Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools'
if (-not $PlatformToolsPath) {
    $profilePath = [Environment]::GetFolderPath('UserProfile')
    $profileLocal = Join-Path $profilePath 'AppData/Local'
    $PlatformToolsPath = @(
        (Join-Path $env:LOCALAPPDATA $wingetTools)
        (Join-Path $profileLocal $wingetTools)
        (Join-Path $profileLocal 'Android/Sdk/platform-tools')
    ) | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'fastboot.exe') -PathType Leaf } | Select-Object -First 1
}
$fastboot = if ($PlatformToolsPath) { Join-Path $PlatformToolsPath 'fastboot.exe' }
$imagePath = Join-Path $root 'data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3-bdfsid.img'
$image = (Resolve-Path -LiteralPath $imagePath).Path
$expectedHash = 'B635AACA79B5C25D79BF10758851A70A8EB2DB7F74BC019FD1E0731E71D3FEC2'
$serial = 'ELISH_SERIAL'

function Assert-BootImage {
    if ((Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash -ne $expectedHash) {
        throw 'UEFI SHA-256 mismatch.'
    }
}

function Invoke-Fastboot([string]$Arguments, [int]$WaitMilliseconds) {
    $startInfo = [Diagnostics.ProcessStartInfo]::new($fastboot, $Arguments)
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true

    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $startInfo
    $started = $false
    try {
        $started = $process.Start()
        if (-not $started) { throw 'Could not start fastboot.' }
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($WaitMilliseconds)) {
            throw 'Fastboot did not return before the timeout. Check the tablet screen and USB connection.'
        }
        return @{
            ExitCode = $process.ExitCode
            Output = $stdout.GetAwaiter().GetResult()
            ErrorOutput = $stderr.GetAwaiter().GetResult()
        }
    } finally {
        try {
            if ($started -and -not $process.HasExited) {
                try { $process.Kill() } catch [InvalidOperationException] {
                    if (-not $process.HasExited) { throw }
                }
            }
        } finally {
            $process.Dispose()
        }
    }
}

Assert-BootImage
if (-not $fastboot -or -not (Test-Path -LiteralPath $fastboot -PathType Leaf)) {
    throw 'Platform Tools fastboot.exe was not found. Pass its directory with -PlatformToolsPath.'
}
Write-Output "UEFI_SHA256_OK=$expectedHash"
if ($CheckOnly) { return }

Write-Output "WAITING_FOR_FASTBOOT=$serial"
$timer = [Diagnostics.Stopwatch]::StartNew()
$deadlineMs = $TimeoutSeconds * 1000
do {
    $remainingMs = [int][Math]::Max(1, $deadlineMs - $timer.ElapsedMilliseconds)
    $probe = Invoke-Fastboot 'devices' ([Math]::Min(5000, $remainingMs))
    if ($probe.ExitCode -ne 0) { throw "fastboot devices failed. $($probe.ErrorOutput)" }
    $devices = $probe.Output -split '\r?\n'
    if ($devices -match ('^' + $serial + '\s+fastboot\s*$')) {
        Write-Output "FASTBOOT_READY=$serial"
        Assert-BootImage
        $boot = Invoke-Fastboot ('-s ' + $serial + ' boot "' + $image + '"') 30000
        if ($boot.ExitCode -ne 0) { throw "Temporary fastboot boot failed. $($boot.ErrorOutput)" }
        ($boot.Output + $boot.ErrorOutput).Trim()
        Write-Output "BOOT_SENT=$serial"
        return
    }
    $remainingMs = [int][Math]::Max(0, $deadlineMs - $timer.ElapsedMilliseconds)
    Start-Sleep -Milliseconds ([Math]::Min(750, $remainingMs))
} while ($timer.ElapsedMilliseconds -lt $deadlineMs)

throw "Fastboot did not detect $serial within $TimeoutSeconds seconds."
