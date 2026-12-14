param([Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run)
$ErrorActionPreference = 'Stop'
$logger = "ElishFrame15-$Run"
$out = Join-Path $PSScriptRoot 'result'
$key = "HKLM:\SYSTEM\CurrentControlSet\Control\WMI\Autologger\$logger"
if ((Split-Path $PSScriptRoot -Leaf) -ne "r15-$Run") { throw 'Run path mismatch' }

function Get-R15BootMode([string]$Options) {
    $tokens = @($Options -split '\s+')
    if (($tokens -contains 'NODEBUG') -and ($tokens -contains 'DEBUG')) { return 'unknown' }
    if ($tokens -contains 'NODEBUG') { return 'service' }
    if (($tokens -contains 'DEBUG') -and ($tokens -contains 'DEBUGPORT=NET')) { return 'debug' }
    return 'unknown'
}

function Write-Receipt([string]$Name, $Record) {
    $bytes = [Text.Encoding]::UTF8.GetBytes(($Record | ConvertTo-Json -Compress))
    $temp = Join-Path $out ([Guid]::NewGuid().ToString('N') + '.tmp')
    $stream = [IO.File]::Open($temp, 'CreateNew', 'Write', 'None')
    try { $stream.Write($bytes, 0, $bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
    [IO.File]::Move($temp, (Join-Path $out $Name))
}

$attempt = [Guid]::NewGuid().ToString('N')
$record = [ordered]@{run=$Run; logger=$logger; utc=[DateTime]::UtcNow.ToString('o'); boot_utc=$null; mode=$null; etl=$null}
try {
    $config = Get-ItemProperty -LiteralPath $key
    if ($config.Start -eq 0) { return }
    if ([Guid]$config.Guid -ne [Guid]$Run) { throw 'AutoLogger identity mismatch' }
    # Disarm the NEXT Windows boot. This leaves the current kernel session running.
    Set-ItemProperty -LiteralPath $key -Name Start -Value 0
    (Get-Item -LiteralPath $key).Flush()
    $options = (Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control' -Name SystemStartOptions).SystemStartOptions
    $record.mode = Get-R15BootMode $options
    $record.boot_utc = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
    $active = Get-EtwTraceSession -Name $logger -ErrorAction Stop
    if ($active.Name -ne $logger) { throw 'AutoLogger is not active' }
    $path = $active.LocalFilePath -replace '^\\\?\?\\', '' -replace '^\\\\\?\\', ''
    if (![IO.Path]::IsPathRooted($path)) { throw 'ETW returned a relative trace path' }
    $record.etl = [IO.Path]::GetFullPath($path)
    if ((Split-Path $record.etl -Parent) -ne $out -or
        (Split-Path $record.etl -Leaf) -notmatch '^frame\.etl(\.\d{3,4})?$') { throw 'Unexpected AutoLogger file path' }
    if ($record.mode -ne 'debug') {
        Write-Receipt "skipped-$attempt.json" $record
        if ($record.mode -eq 'service') { Stop-EtwTraceSession -Name $logger; return }
    } else {
        Write-Receipt 'boot-started.json' $record
    }
    # Bound the recording if nobody logs in, or if the interactive task never finishes.
    $watch = [Diagnostics.Stopwatch]::StartNew()
    while ($watch.Elapsed.TotalSeconds -lt 600) {
        if (Test-Path -LiteralPath "$out/exit.txt") { return }
        Start-Sleep -Seconds 5
    }
    $sessions = @(Get-EtwTraceSession -Name '*' | Where-Object Name -eq $logger)
    if ($sessions) { Stop-EtwTraceSession -Name $logger }
    Write-Receipt "startup-deadline-$attempt.json" $record
} catch {
    $record['error'] = $_.Exception.Message
    Write-Receipt "startup-error-$attempt.json" $record
    throw
}
