param(
    [string]$InfPath = (Join-Path $PSScriptRoot 'package\ElishA650Gpu0.inf')
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..\..')
$inventory = Join-Path $root 'baseline-audit-20261112\error-devices-soid3.txt'
$device = @(Get-Content -LiteralPath $inventory | ForEach-Object {
    $parts = $_ -split '\|'
    if ($parts.Length -ge 8 -and $parts[0] -like 'ACPI\VEN_QCOM&DEV_253A*&REV_0D1E\0' -and
        $parts[1] -eq 'Display' -and $parts[6] -eq 'QCDX') { $parts }
})
if ($device.Count -ne 8) { throw 'Expected one archived 0D1E QCDX device record.' }
$hardwareIds = $device[5] -split ';'
$expectedId = $device[0] -replace '\\[^\\]+$', ''
if ($hardwareIds[0] -cne $expectedId) { throw 'Archived instance and hardware IDs disagree.' }

# INF syntax and target architecture are verified by the WDK build.
$sections = @{}
$section = ''
foreach ($line in Get-Content -LiteralPath $InfPath) {
    $line = ($line -split ';', 2)[0].Trim()
    if (!$line) { continue }
    if ($line -match '^\[([^\]]+)\]$') {
        $section = $Matches[1]
        if ($sections.ContainsKey($section)) { throw "Duplicate INF section $section" }
        $sections[$section] = @()
    } else {
        if (!$section) { throw 'INF entry before its section' }
        $sections[$section] += $line
    }
}
$models = 'Models.NTarm64.10.0...26100'
if ($sections['Manufacturer'].Count -ne 1 -or
    $sections['Manufacturer'][0] -notmatch '^%ProviderName%=Models,NTarm64\.10\.0\.\.\.26100$' -or
    @($sections.Keys | Where-Object { $_ -like 'Models*' }).Count -ne 1 -or
    $sections[$models].Count -ne 1 -or $sections[$models][0] -notmatch '^%DeviceDesc%=Install,([^,]+)$') {
    throw 'Expected one Windows 11 24H2 ARM64 model with one matching hardware ID.'
}
$packageId = $Matches[1]
if ($packageId -cne $expectedId -or
    $sections['Install.Services'].Count -ne 1 -or
    $sections['Install.Services'][0] -ne 'AddService=ElishA650Gpu0,0x00000002,Service' -or
    $sections['Service'] -notcontains 'ServiceBinary=%13%\ElishA650Gpu0.sys') {
    throw 'Unexpected target binding or associated service.'
}

$fixtures = [ordered]@{
    'archived QCDX GPU0' = @{ Ids = $hardwareIds; Match = $true }
    'case-insensitive ACPI hardware ID' = @{ Ids = @($expectedId.ToLowerInvariant()); Match = $true }
    'other observed GPU revision' = @{ Ids = @(($expectedId -replace '0D1E$', '011E'), $hardwareIds[1]); Match = $false }
    'revision-free compatible ID only' = @{ Ids = @($hardwareIds[1], 'ACPI\QCOM253A'); Match = $false }
    'QCOQCOXA display adapter' = @{ Ids = @('ACPI\QCOQCOXA'); Match = $false }
    'Microsoft Basic Display' = @{ Ids = @('ROOT\BASICDISPLAY'); Match = $false }
    'synthetic A650 fixture' = @{ Ids = @('ROOT\ELISHA6XX'); Match = $false }
    'VirtIO PCI fixture' = @{ Ids = @('PCI\VEN_1AF4&DEV_1050'); Match = $false }
}
foreach ($fixture in $fixtures.GetEnumerator()) {
    $actual = $fixture.Value.Ids -contains $packageId
    if ($actual -ne $fixture.Value.Match) { throw "Unexpected match for $($fixture.Key)" }
    Write-Output "PASS: INF mock $($fixture.Key) match=$actual"
}
Write-Output "PASS: exact archived GPU0 binding $packageId and associated service ElishA650Gpu0"
