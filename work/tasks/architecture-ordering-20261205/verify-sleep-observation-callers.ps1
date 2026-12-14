[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'SLEEP-OBSERVATION-CALLERS.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { throw "Unsupported sleep caller schema: $($manifest.schema)" }
if ([string]$manifest.sourceAuthority -ne 'work/dev/aoss-stats') { $failures.Add('sourceAuthority changed unexpectedly') }
if (-not [string]::IsNullOrWhiteSpace([string]$manifest.canonicalPublic)) {
    $failures.Add('canonicalPublic must remain null until the sleep source/package decision is resolved')
}
$allowed = @('candidate-source', 'package-consumer', 'runtime-observer', 'log-consumer')
$groupCount = 0
foreach ($group in @($manifest.groups)) {
    $groupCount++
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
        if ([string]$relative -like 'work/dev/signed/*' -or [string]$relative -like 'work/runs/*' -or [string]$relative -like 'secrets/*' -or [string]$relative -like 'backup/*') {
            $failures.Add("protected path is not allowed: $relative")
        }
    }
}

$packInstall = Get-Content -LiteralPath (Join-Path $Workspace 'work\dev\pack1\pack-install.ps1') -Raw
$finish = Get-Content -LiteralPath (Join-Path $Workspace 'work\dev\pack1\finish-sleepst.ps1') -Raw
$rollback = Get-Content -LiteralPath (Join-Path $Workspace 'work\dev\pack1\pack-rollback.ps1') -Raw
if ($packInstall -notmatch [regex]::Escape('elishsleepst.sys')) { $failures.Add('pack-install.ps1 does not reference elishsleepst.sys') }
if ($packInstall -notmatch [regex]::Escape('elishsleepst_system.cmd')) { $failures.Add('pack-install.ps1 does not reference elishsleepst_system.cmd') }
if ($finish -notmatch [regex]::Escape('elishsleepst_system.cmd')) { $failures.Add('finish-sleepst.ps1 does not reference elishsleepst_system.cmd') }
if ($rollback -notmatch [regex]::Escape('elishsleepst_system.cmd')) { $failures.Add('pack-rollback.ps1 does not reference elishsleepst_system.cmd') }
if ($rollback -notmatch [regex]::Escape('elishsleepst.sys')) { $failures.Add('pack-rollback.ps1 does not reference elishsleepst.sys') }
$observerPaths = @(
    'work\dev\pack1\aoss-read.ps1',
    'work\dev\pack1\after-lpm.ps1',
    'work\dev\pack1\sleep-read.ps1',
    'work\dev\sleep-ready\sleep-snapshot.ps1'
)
foreach ($path in $observerPaths) {
    $content = Get-Content -LiteralPath (Join-Path $Workspace $path) -Raw
    if ($content -notmatch 'elishsleepst') { $failures.Add("observer missing service reference: $path") }
    if ($content -notmatch 'Sleep_') { $failures.Add("observer missing Sleep_* contract: $path") }
}
$sourceHelper = Join-Path $Workspace 'work\dev\aoss-stats\elishsleepst_system.cmd'
$packageHelper = Join-Path $Workspace 'work\dev\pack1\elishsleepst_system.cmd'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $sourceHelper).Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $packageHelper).Hash) {
    $failures.Add('aoss-stats and pack1 SYSTEM helpers diverged')
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$($_)" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output "Groups=$groupCount"
Write-Output 'CanonicalPublic=UNRESOLVED'
Write-Output 'SourceAuthority=work/dev/aoss-stats'
Write-Output 'DuplicateHelper=EQUIVALENT'
Write-Output 'Deletion=NOT-AUTHORIZED-BEFORE-PACKAGE-MIGRATION'
Write-Output 'ExecutionState=NOT-EXECUTED'
