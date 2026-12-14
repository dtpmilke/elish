[CmdletBinding()]
param(
    [ValidateSet('Check', 'Apply', 'Restore')]
    [string]$Mode = 'Check'
)

$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$processor = Get-CimInstance Win32_Processor
if ($processor.Architecture -ne 12) { throw 'Expected ARM64' }
$driver = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
if ($driver.State -ne 'Running') { throw 'QCDX is not running' }
$image = $driver.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot
$image = $image -replace '^\\\?\?\\', ''
if ($image -match '^System32\\') { $image = Join-Path $env:SystemRoot $image }
$hash = (Get-FileHash -LiteralPath $image).Hash
$expected = '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
if ($hash -ne $expected) { throw 'Unexpected running QCDX hash' }

$keyPath = 'SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS'
$names = 'EnableSystemCache', 'EnableSysCacheForGpuhtw'
$backup = 'C:\Games\elish-system-cache-ab-20261204-original.json'
$lastBoot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$hklm = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine', 'Registry64')
try {
    $key = $hklm.OpenSubKey($keyPath, ($Mode -ne 'Check'))
    if (!$key) { throw "Registry key unavailable: $keyPath" }
    try {
        $before = [ordered]@{}
        foreach ($name in $names) {
            if ($key.GetValueKind($name) -ne [Microsoft.Win32.RegistryValueKind]::DWord) { throw "Expected DWORD: $name" }
            $before[$name] = [int]$key.GetValue($name)
        }
        "$Mode HOST=$env:COMPUTERNAME LAST_BOOT=$($lastBoot.ToString('o')) P2J=$hash"
        $before | ConvertTo-Json -Compress
        if ($Mode -eq 'Check') { return }
        if ($Mode -eq 'Apply') {
            if ($before[$names[0]] -ne 1 -or $before[$names[1]] -ne 1) { throw 'Expected original 1/1 baseline' }
            $saved = [ordered]@{ Host = $env:COMPUTERNAME; DriverSHA256 = $hash; Key = $keyPath; LastBoot = $lastBoot.ToString('o'); Values = $before }
            $stream = [IO.File]::Open($backup,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try {
                $bytes = [Text.Encoding]::UTF8.GetBytes(($saved | ConvertTo-Json -Compress -Depth 3))
                $stream.Write($bytes, 0, $bytes.Length)
                $stream.Flush($true)
            } finally { $stream.Dispose() }
            $desired = 0
        } else {
            $saved = Get-Content -LiteralPath $backup -Raw | ConvertFrom-Json
            if ($saved.Host -ne $env:COMPUTERNAME -or $saved.DriverSHA256 -ne $hash -or $saved.Key -ne $keyPath -or
                $saved.Values.($names[0]) -ne 1 -or $saved.Values.($names[1]) -ne 1) {
                throw 'Backup does not match the baseline'
            }
            if ($before[$names[0]] -notin 0,1 -or $before[$names[1]] -notin 0,1) { throw 'Values changed outside the experiment' }
            $desired = 1
        }
        try {
            foreach ($name in $names) {
                if ($key.GetValue($name) -ne $desired) { $key.SetValue($name, $desired, 'DWord') }
            }
            $key.Flush()
            foreach ($name in $names) {
                if ($key.GetValueKind($name) -ne [Microsoft.Win32.RegistryValueKind]::DWord -or
                    $key.GetValue($name) -ne $desired) { throw "Readback mismatch: $name" }
            }
        } catch {
            foreach ($name in $names) { if ($key.GetValue($name) -ne $before[$name]) { $key.SetValue($name, $before[$name], 'DWord') } }
            $key.Flush()
            throw
        }
        "CACHE_AB_READBACK=$desired/$desired BACKUP=$backup"
    } finally { $key.Dispose() }
} finally { $hklm.Dispose() }
