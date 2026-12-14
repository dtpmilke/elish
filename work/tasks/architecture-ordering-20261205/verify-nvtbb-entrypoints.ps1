[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'NVTBB-ENTRYPOINTS.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { throw "Unsupported nvtbb entrypoint schema: $($manifest.schema)" }
$allowed = @('historical-base','historical-wdt','historical-experiment','active-local-evidence','active-variant-not-executed','canonical-public','consumer-not-builder')
$canonicalCount = 0
$groupCount = 0

foreach ($group in $manifest.groups) {
    $groupCount++
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    if ($group.status -eq 'canonical-public') { $canonicalCount++ }
    foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
    if ($group.status -eq 'active-local-evidence' -and @($group.callers).Count -eq 0) {
        $failures.Add("active local group has no caller: $($group.id)")
    }
    if ($group.status -eq 'active-variant-not-executed' -and [string]$group.executionState -ne 'not-executed') {
        $failures.Add("active variant must remain not-executed: $($group.id)")
    }
}

if ($canonicalCount -ne 1) { $failures.Add("expected one canonical-public group, got $canonicalCount") }
if ([string]$manifest.canonicalPublic -ne 'release/touch/build.py') { $failures.Add('canonicalPublic changed unexpectedly') }

$local = Join-Path $Workspace 'work\dev\nvtbb-disp\nvtbb.c'
$public = Join-Path $Workspace 'release\touch\nvtbb.c'
if ((Test-Path -LiteralPath $local -PathType Leaf) -and (Test-Path -LiteralPath $public -PathType Leaf)) {
    $localHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $local).Hash
    $publicHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $public).Hash
    if ($localHash -ne $publicHash) { $failures.Add("display local/public source mismatch: $localHash != $publicHash") }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output "Groups=$groupCount"
Write-Output 'CanonicalPublic=release/touch/build.py'
Write-Output 'DisplaySourceEquivalence=PASS'
