[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$manifestNames = @('ELISHBAT-CALLERS.json', 'ELISHBL-CALLERS.json')
$failures = [System.Collections.Generic.List[string]]::new()
$allowed = @('historical-base', 'active-local-evidence', 'candidate-unconsumed', 'release-derived')
$manifests = @()

foreach ($name in $manifestNames) {
    $path = Join-Path $TaskRoot $name
    $m = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    $manifests += $m
    if ($m.schema -ne 1) { $failures.Add("unsupported schema: $name") }
    foreach ($relative in @($m.localCandidate, $m.releaseSource)) {
        if (-not (Test-Path -LiteralPath (Join-Path $Workspace ([string]$relative -replace '/', '\')) -PathType Leaf)) {
            $failures.Add("missing top-level path $name`: $relative")
        }
    }
    foreach ($group in $m.groups) {
        if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
        foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
            $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
            if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
        }
        if ($group.status -eq 'active-local-evidence' -and @($group.callers).Count -eq 0) {
            $failures.Add("active local group has no caller: $($group.id)")
        }
    }
}

$batBase = Join-Path $Workspace 'data\share\src\elishbat\elishbat.c'
$batLocal = Join-Path $Workspace 'work\dev\chg-ctl6\src\elishbat.c'
$batRelease = Join-Path $Workspace 'release\drivers\elishbat\elishbat.c'
$blBase = Join-Path $Workspace 'data\share\src\elishbl\elishbl.c'
$blLocal = Join-Path $Workspace 'work\dev\backlight2\elishbl\elishbl.c'
$blRelease = Join-Path $Workspace 'release\drivers\elishbl\elishbl.c'

foreach ($p in @($batBase, $batLocal, $batRelease, $blBase, $blLocal, $blRelease)) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { $failures.Add("missing source for hash check: $p") }
}
if ($failures.Count -eq 0) {
    $batBaseHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $batBase).Hash
    $batLocalHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $batLocal).Hash
    $batReleaseHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $batRelease).Hash
    if ($batBaseHash -eq $batLocalHash) { $failures.Add('elishbat base and local candidate unexpectedly equivalent') }
    if ($batLocalHash -ne $batReleaseHash) { $failures.Add('elishbat local candidate and release source mismatch') }

    $blBaseHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $blBase).Hash
    $blLocalHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $blLocal).Hash
    $blReleaseHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $blRelease).Hash
    if ($blBaseHash -eq $blLocalHash -or $blBaseHash -eq $blReleaseHash -or $blLocalHash -eq $blReleaseHash) {
        $failures.Add('elishbl sources unexpectedly equivalent')
    }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('Groups=' + (($manifests | ForEach-Object { @($_.groups).Count } | Measure-Object -Sum).Sum))
Write-Output 'ElishbatReleaseEquivalence=PASS'
Write-Output 'ElishblSourceSeparation=PASS'
