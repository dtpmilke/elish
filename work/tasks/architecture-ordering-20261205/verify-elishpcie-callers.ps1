[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'ELISHPCIE-CALLERS.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { throw "Unsupported elishpcie caller schema: $($manifest.schema)" }
$allowed = @('historical-base','historical-copy','active-local-evidence','release-derived')
$counts = @{}
foreach ($group in $manifest.groups) {
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    if (-not $counts.ContainsKey([string]$group.status)) { $counts[[string]$group.status] = 0 }
    $counts[[string]$group.status]++
    foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
    if ($group.status -eq 'active-local-evidence' -and @($group.callers).Count -eq 0) {
        $failures.Add("active local group has no caller: $($group.id)")
    }
}

$base = Join-Path $Workspace 'data\share\src\elishpcie\elishpcie.c'
$gpio = Join-Path $Workspace 'work\dev\elishpcie-gpio20\src\elishpcie.c'
$release = Join-Path $Workspace 'release\drivers\elishpcie\elishpcie.c'
if ((Test-Path $base) -and (Test-Path $gpio) -and (Test-Path $release)) {
    $baseHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $base).Hash
    $gpioHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $gpio).Hash
    $releaseHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $release).Hash
    if ($baseHash -eq $gpioHash) { $failures.Add('base and GPIO20 sources unexpectedly equivalent') }
    if ($gpioHash -ne $releaseHash) { $failures.Add('GPIO20 source and release source mismatch') }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('Groups=' + @($manifest.groups).Count)
Write-Output 'LocalCandidate=work/dev/elishpcie-gpio20/build.ps1'
Write-Output 'ReleaseSourceEquivalence=PASS'
