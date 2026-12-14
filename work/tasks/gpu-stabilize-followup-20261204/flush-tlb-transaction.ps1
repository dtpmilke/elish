param(
    [ValidateSet('Read','Apply','Restore')][string]$Action = 'Read',
    [long]$ExpectedBoot = 0
)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or (Get-CimInstance Win32_Processor).Architecture -ne 12) {
    throw 'Unexpected host or architecture'
}
$driverHashes = @{
    QCDX='30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
    qcsmmu='9324E50E1A5980B27134DA1C60DC4D4BD2ADD34FCA1F8F2A5073A862FD8674AD'
}
foreach ($name in $driverHashes.Keys) {
    $driver = Get-CimInstance Win32_SystemDriver -Filter "Name='$name'"
    if (!$driver -or $driver.State -ne 'Running') { throw "$name is not running" }
    $path = ($driver.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot) -replace '^\\\?\?\\', ''
    if ($path -match '^System32\\') { $path = Join-Path $env:SystemRoot $path }
    if ((Get-FileHash -LiteralPath $path).Hash -ne $driverHashes[$name]) { throw "Unexpected $name hash" }
}
$boot = (Get-WinEvent -FilterHashtable @{ LogName='System'; ProviderName='Microsoft-Windows-Kernel-General'; Id=12 } -MaxEvents 1).RecordId
$path = 'SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS'
$name = 'FlushTLBOnEverySubmit'
$method = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine','Registry64')
try {
    $key = $method.OpenSubKey($path,($Action -ne 'Read'))
    if (!$key) { throw 'GRAPHICS unavailable' }
    try {
        if ($key.GetValueKind('EnableSystemCache') -ne 'DWord' -or $key.GetValue('EnableSystemCache') -ne 1 -or
            $key.GetValueKind($name) -ne 'DWord' -or $key.GetValue($name) -notin 0,1) {
            throw 'Unexpected System Cache or FlushTLB state'
        }
        $current = [int]$key.GetValue($name)
        $state = [ordered]@{ Host=$env:COMPUTERNAME; BootRecord=$boot; Path=$path; Name=$name; Kind='DWord'; Value=$current; EnableSystemCache=1 }
        'FLUSH_STATE=' + ($state | ConvertTo-Json -Compress)
        if ($Action -eq 'Read') { return }
        if (!$ExpectedBoot -or $ExpectedBoot -ne $boot) { throw 'Windows boot record changed' }
        $wpr = wpr.exe -status | Out-String
        if ($LASTEXITCODE -ne 0 -or $wpr -notmatch '(?im)^\s*WPR is not recording\s*$' -or
            (Get-Process -Name Speed,Notepad,setup,msiexec -ErrorAction SilentlyContinue)) { throw 'Windows is busy' }
        $backup = Join-Path $PSScriptRoot 'baseline.json'
        if ($Action -eq 'Apply') {
            if ($current -ne 1) { throw 'Expected FlushTLBOnEverySubmit=1' }
            $bytes = [Text.Encoding]::UTF8.GetBytes(($state | ConvertTo-Json -Compress))
            $stream = [IO.File]::Open($backup,'CreateNew','Write','Read')
            try { $stream.Write($bytes,0,$bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
            $desired = 0
        } else {
            if ($current -ne 0) { throw 'Expected FlushTLBOnEverySubmit=0' }
            $desired = 1
        }
        $previous = Get-Content -LiteralPath $backup -Raw | ConvertFrom-Json
        if ($previous.Host -ne $env:COMPUTERNAME -or $previous.Path -ne $path -or $previous.Name -ne $name -or
            $previous.Kind -ne 'DWord' -or $previous.Value -ne 1 -or $previous.EnableSystemCache -ne 1 -or
            ($Action -eq 'Apply' -and $previous.BootRecord -ne $boot)) { throw 'Backup readback mismatch' }
        if ($key.GetValue($name) -ne $current -or $key.GetValue('EnableSystemCache') -ne 1) { throw 'Preflight value changed' }
        try {
            $key.SetValue($name,$desired,'DWord')
            $key.Flush()
            if ($key.GetValue($name) -ne $desired -or $key.GetValueKind($name) -ne 'DWord' -or $key.GetValue('EnableSystemCache') -ne 1) {
                throw 'Registry verification failed'
            }
        } catch {
            if ($key.GetValue($name) -eq $desired) { $key.SetValue($name,$current,'DWord'); $key.Flush() }
            throw
        }
        "FLUSH_${Action}_OK VALUE=$desired BOOT_RECORD=$boot"
    } finally { $key.Dispose() }
} finally { $method.Dispose() }
