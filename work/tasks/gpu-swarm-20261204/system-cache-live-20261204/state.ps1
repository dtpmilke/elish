param(
    [ValidateSet('Read', 'Apply', 'Restore')][string]$Mode = 'Read',
    [string]$ExpectedBoot
)
$ErrorActionPreference = 'Stop'
$base = 'SOFTWARE\QCOM\Drivers\DxKMD'
$target = "$base\GRAPHICS"
$name = 'EnableSystemCache'
$expectedQcdx = '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
$rollbackPath = Join-Path $PSScriptRoot 'rollback.json'

function Get-DriverHash($Name) {
    $driver = Get-CimInstance Win32_SystemDriver -Filter "Name='$Name'"
    if (!$driver -or $driver.State -ne 'Running') { throw "$Name is not running" }
    $file = ($driver.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot) -replace '^\\\?\?\\', ''
    if ($file -match '^System32\\') { $file = Join-Path $env:SystemRoot $file }
    (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
}

function Read-Value($Registry, $Path, $Name) {
    $key = $Registry.OpenSubKey($Path, $false)
    if (!$key) { return [ordered]@{ State = 'KeyAbsent' } }
    try {
        if ($Name -notin $key.GetValueNames()) { return [ordered]@{ State = 'Absent' } }
        [ordered]@{ State = 'Present'; Kind = $key.GetValueKind($Name).ToString(); Value = $key.GetValue($Name) }
    } finally { $key.Dispose() }
}

if ($env:COMPUTERNAME -ne 'REDACTED' -or (Get-CimInstance Win32_Processor).Architecture -ne 12) {
    throw 'Unexpected host or architecture'
}
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
$gpu = @(Get-PnpDevice -Class Display -PresentOnly | Where-Object FriendlyName -like '*Adreno*650*')
if ($gpu.Count -ne 1 -or $gpu[0].Status -ne 'OK') { throw 'Adreno 650 is not OK' }
$qcdx = Get-DriverHash 'QCDX'
if ($qcdx -ne $expectedQcdx) { throw "Unexpected QCDX SHA-256: $qcdx" }
$smmu = Get-DriverHash 'qcsmmu'
$registry = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine', 'Registry64')
try {
    $current = Read-Value $registry $target $name
    if ($current.State -ne 'Present' -or $current.Kind -ne 'DWord' -or $current.Value -notin 0,1) {
        throw 'Expected a GRAPHICS EnableSystemCache DWORD with value 0 or 1'
    }
    $fixed = [ordered]@{
        MdpbltCache = Read-Value $registry "$base\MDPBLT" $name
        RootGpuhtw = Read-Value $registry $base 'EnableSysCacheForGpuhtw'
        RootFlushTlb = Read-Value $registry $base 'FlushTLBOnEverySubmit'
        GraphicsGpuhtw = Read-Value $registry $target 'EnableSysCacheForGpuhtw'
        GraphicsFlushTlb = Read-Value $registry $target 'FlushTLBOnEverySubmit'
        SmmuPtCaching = Read-Value $registry 'SYSTEM\CurrentControlSet\Services\qcsmmu\Parameters' 'EnablePtCaching'
    }
    foreach ($value in 'TdrLevel','TdrDelay','TdrDdiDelay') {
        $fixed[$value] = Read-Value $registry 'SYSTEM\CurrentControlSet\Control\GraphicsDrivers' $value
    }
    foreach ($adapter in '0002','0003') {
        $class = 'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
        $fixed["DisableDCVS$adapter"] = Read-Value $registry "$class\$adapter" 'DisableDCVS'
    }
    $state = [ordered]@{
        Host = $env:COMPUTERNAME; BootUtc = $boot; Qcdx = $qcdx; Smmu = $smmu
        TargetPath = $target; TargetName = $name; Target = $current; Controls = $fixed
    }
    if ($Mode -eq 'Read') {
        'STATE=' + ($state | ConvertTo-Json -Depth 6 -Compress)
        return
    }
    if (!$ExpectedBoot -or [Math]::Abs(([DateTimeOffset]::Parse($boot) - [DateTimeOffset]::Parse($ExpectedBoot)).TotalSeconds) -gt 1) {
        throw "Boot changed: $boot"
    }
    if ($Mode -eq 'Apply') {
        if ($current.Value -ne 1) { throw 'Expected untouched baseline 1 before Apply' }
        $desired = 0
        $bytes = [Text.Encoding]::UTF8.GetBytes(($state | ConvertTo-Json -Depth 6))
        $stream = [IO.File]::Open($rollbackPath, 'CreateNew', 'Write', 'Read')
        try { $stream.Write($bytes, 0, $bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
        $saved = Get-Content -LiteralPath $rollbackPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $savedBoot = if ($saved.BootUtc -is [datetime]) { $saved.BootUtc.ToUniversalTime().ToString('o') }
                     else { [DateTimeOffset]::Parse($saved.BootUtc).UtcDateTime.ToString('o') }
        if ($saved.Target.Value -ne 1 -or $savedBoot -ne $boot -or $saved.Qcdx -ne $qcdx) { throw 'Rollback readback mismatch' }
    } else {
        $saved = Get-Content -LiteralPath $rollbackPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($current.Value -ne 0 -or $saved.Target.Value -ne 1 -or $saved.Target.Kind -ne 'DWord' -or
            $saved.Qcdx -ne $qcdx -or $saved.Smmu -ne $smmu -or $saved.Host -ne $env:COMPUTERNAME -or
            $saved.TargetPath -ne $target -or $saved.TargetName -ne $name) { throw 'Rollback baseline mismatch' }
        $desired = 1
    }
    $key = $registry.OpenSubKey($target, $true)
    if (!$key) { throw 'Could not open GRAPHICS for writing' }
    try {
        if ($key.GetValueKind($name).ToString() -ne 'DWord' -or $key.GetValue($name) -ne $current.Value) {
            throw 'Registry value changed since preflight'
        }
        try {
            $key.SetValue($name, $desired, 'DWord')
            $key.Flush()
            if ($key.GetValueKind($name).ToString() -ne 'DWord' -or $key.GetValue($name) -ne $desired) {
                throw 'Registry readback mismatch'
            }
        } catch {
            if ($key.GetValue($name) -eq $desired) { $key.SetValue($name, $current.Value, 'DWord'); $key.Flush() }
            throw
        }
    } finally { $key.Dispose() }
    "REGISTRY_$($Mode.ToUpperInvariant())_OK VALUE=$desired BOOT=$boot ROLLBACK=$rollbackPath"
} finally { $registry.Dispose() }
