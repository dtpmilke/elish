[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$self = $MyInvocation.MyCommand.Name
$problems = [System.Collections.Generic.List[string]]::new()
$verifiers = @(Get-ChildItem -LiteralPath $taskRoot -Filter 'verify-*.ps1' -File |
    Where-Object { $_.Name -ne $self } | Sort-Object Name)
$contents = @{}

foreach ($file in $verifiers) {
    $contents[$file.Name] = Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8
}

$ps7OnlyPatterns = @(
    '\[Convert\]::FromHexString\s*\(',
    '(?im)\bForEach-Object\s+-Parallel\b',
    '(?im)\b-AsByteStream\b',
    '(?m)^\s*using\s+namespace\b'
)
foreach ($file in $verifiers) {
    foreach ($pattern in $ps7OnlyPatterns) {
        if ($contents[$file.Name] -match $pattern) {
            [void]$problems.Add("$($file.Name): PowerShell 7-only construct matched $pattern")
        }
    }
}

$nonAsciiJsonCount = 0
foreach ($json in @(Get-ChildItem -LiteralPath $taskRoot -Filter '*.json' -File)) {
    $hasNonAscii = $false
    foreach ($byte in [IO.File]::ReadAllBytes($json.FullName)) {
        if ($byte -gt 127) { $hasNonAscii = $true; break }
    }
    if (-not $hasNonAscii) { continue }
    $nonAsciiJsonCount++
    $namePattern = [regex]::Escape($json.Name)
    foreach ($file in $verifiers) {
        $text = $contents[$file.Name]
        if ($text -match $namePattern -and $text -match '(?i)ConvertFrom-Json' -and $text -notmatch '(?i)-Encoding\s+UTF8') {
            [void]$problems.Add("$($file.Name): non-ASCII JSON manifest $($json.Name) is read without -Encoding UTF8")
        }
    }
}

if ($problems.Count -gt 0) { throw "offline verifier compatibility failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Compatibility = 'Windows PowerShell 5.1'
    VerifiersScanned = $verifiers.Count
    StaticRules = $ps7OnlyPatterns.Count
    NonAsciiJsonManifests = $nonAsciiJsonCount
}
