[CmdletBinding()]
param(
    [switch]$FailOnFinding
)

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$Release = Join-Path $Workspace 'release'
$PolicyPath = Join-Path $TaskRoot 'RELEASE-EXCLUSIONS.json'
$Policy = Get-Content -LiteralPath $PolicyPath -Raw | ConvertFrom-Json
$excluded = @($Policy.binaryAndFirmwareExtensionsExcludedFromTextHeuristics | ForEach-Object {
    $extension = ([string]$_).ToLowerInvariant()
    if ([string]::IsNullOrWhiteSpace($extension) -or -not $extension.StartsWith('.')) {
        throw "Invalid binary/firmware exclusion extension in policy: $extension"
    }
    $extension
})
if ($excluded.Count -eq 0) { throw 'Policy has no binary/firmware exclusions' }
$patterns = @(
    'BEGIN\s+(RSA|EC|OPENSSH|PRIVATE)\s+KEY',
    'PRIVATE\s+KEY',


    'api[_-]?key\s*[:=]',
    'secret\s*[:=]',
    '(?<![A-Za-z0-9_])serial(number)?\s*[:=]',
    '\bSN\s*[:=]'
)
$findings = [System.Collections.Generic.List[string]]::new()

if (-not (Test-Path -LiteralPath $Release -PathType Container)) { throw "Missing release directory: $Release" }

foreach ($file in Get-ChildItem -LiteralPath $Release -File -Recurse) {
    if ($excluded -contains $file.Extension.ToLowerInvariant()) { continue }
    $text = Get-Content -LiteralPath $file.FullName -Raw -ErrorAction SilentlyContinue
    if ($null -eq $text) { continue }
    foreach ($pattern in $patterns) {
        foreach ($match in [regex]::Matches($text, $pattern, [Text.RegularExpressions.RegexOptions]::IgnoreCase)) {
            $line = ($text.Substring(0, $match.Index) -split "`n").Count
            $findings.Add(('{0}:{1}:{2}' -f $file.FullName, $line, $pattern))
        }
    }
}

$nameHits = @(Get-ChildItem -LiteralPath $Release -File -Recurse | Where-Object {

})

if ($findings.Count -eq 0 -and $nameHits.Count -eq 0) {
    Write-Output 'Result=PASS'
} else {
    Write-Output 'Result=FINDINGS'
}
Write-Output "TextFindings=$($findings.Count)"
$findings | Select-Object -First 100 | ForEach-Object { Write-Output "Finding=$_" }
Write-Output "FilenameFindings=$($nameHits.Count)"
$nameHits | Select-Object -First 100 | ForEach-Object { Write-Output "Filename=$($_.FullName)" }

if ($FailOnFinding -and ($findings.Count -gt 0 -or $nameHits.Count -gt 0)) { exit 2 }
