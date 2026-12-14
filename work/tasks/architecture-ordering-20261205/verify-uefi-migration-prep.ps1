[CmdletBinding()]
param(
    [switch]$RequireReady
)

$ErrorActionPreference = 'Stop'
$TaskRoot = $PSScriptRoot
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'UEFI-MIGRATION-PREP.json'
$RegistryPath = Join-Path $TaskRoot 'SOURCE-REGISTRY.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath $RegistryPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed|boot_b|BCD)([\\/]|$)'
function Test-ContainedPath([string]$base, [string]$relative) {
    $basePrefix = ([System.IO.Path]::GetFullPath($base)).TrimEnd('\') + '\'
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $base ($relative -replace '/', '\')))
    return $candidate.StartsWith($basePrefix, [System.StringComparison]::OrdinalIgnoreCase)
}

if ($manifest.schema -ne 1) { $failures.Add("unsupported manifest schema: $($manifest.schema)") }
if ([string]$manifest.authority -ne 'external-wsl-mu-silicium') { $failures.Add("unexpected UEFI authority: $($manifest.authority)") }
if ($manifest.canonicalClaim -ne $false) { $failures.Add('external UEFI migration manifest must not claim a canonical source') }
if ([string]$manifest.executionState -ne 'not-executed') { $failures.Add("UEFI migration executionState must remain not-executed: $($manifest.executionState)") }
if ([string]$manifest.status -notin @('blocked-external-export-metadata', 'ready-for-review')) { $failures.Add("unsupported UEFI migration status: $($manifest.status)") }
if ([string]$manifest.variantDecision.status -ne 'unapproved') { $failures.Add('UEFI variantDecision must remain unapproved') }
if ($manifest.variantDecision.selectionRequired -ne $true) { $failures.Add('UEFI variantDecision must require explicit selection') }
if (@($manifest.variantDecision.scope).Count -ne 2 -or @($manifest.variantDecision.allowedStates).Count -ne 2) { $failures.Add('UEFI variantDecision must cover PcieInitDxe/Wi-Fi with two allowed states') }
if (@($manifest.variantDecision.allowedStates | Where-Object { $_ -notin @('external-export', 'local-shadow-evidence-only') }).Count -gt 0) { $failures.Add('UEFI variantDecision contains unsupported allowed state') }
$baseline = $manifest.observedLocalEvidence.documentedBaseline
if ([string]$baseline.commit -notmatch '^[0-9a-f]{40}$') { $failures.Add('observed UEFI baseline commit is not a full SHA-1') }
foreach ($source in @($baseline.sources)) {
    $sourcePath = [string]$source
    $relativeSource = ($sourcePath -replace ':[0-9]+$','') -replace '/', '\'
    if ($relativeSource -match $forbidden) { $failures.Add("forbidden baseline evidence source: $sourcePath"); continue }
    if (-not (Test-ContainedPath $Workspace $relativeSource)) { $failures.Add("baseline evidence escapes workspace: $sourcePath"); continue }
    if (-not (Test-Path -LiteralPath (Join-Path $Workspace $relativeSource))) { $failures.Add("missing baseline evidence source: $sourcePath") }
}
$blobManifest = $manifest.observedLocalEvidence.blobManifest
$blobManifestPath = [string]$blobManifest.path
$blobRoot = Split-Path -Parent (Join-Path $Workspace ($blobManifestPath -replace '/', '\'))
$imageHashMatches = 0
if ($blobManifestPath -match $forbidden) { $failures.Add("forbidden local blob manifest path: $blobManifestPath") }
elseif (-not (Test-ContainedPath $Workspace $blobManifestPath)) { $failures.Add("local blob manifest escapes workspace: $blobManifestPath") }
elseif (-not (Test-Path -LiteralPath (Join-Path $Workspace ($blobManifestPath -replace '/', '\')))) { $failures.Add("missing local blob manifest: $blobManifestPath") }
$imageEvidence = @($blobManifest.uefiImages)
if ($imageEvidence.Count -ne 4) { $failures.Add("expected four observed UEFI image hashes, found $($imageEvidence.Count)") }
foreach ($image in $imageEvidence) {
    $imagePath = [string]$image.path
    if ($imagePath -match $forbidden) { $failures.Add("forbidden observed UEFI image path: $imagePath") }
    if ($imagePath -notmatch '^uefi-images/.+\.img$') { $failures.Add("invalid observed UEFI image path: $imagePath") }
    if (-not (Test-ContainedPath $blobRoot $imagePath)) { $failures.Add("observed UEFI image escapes blob root: $imagePath") }
    $imageAbsolute = Join-Path $blobRoot ($imagePath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $imageAbsolute -PathType Leaf)) {
        $failures.Add("missing observed UEFI image: $imagePath")
    } elseif ((Get-FileHash -LiteralPath $imageAbsolute -Algorithm SHA256).Hash -ine ([string]$image.sha256)) {
        $failures.Add("observed UEFI image hash mismatch: $imagePath")
    } else {
        $imageHashMatches++
    }
    if ([string]$image.sha256 -notmatch '^[0-9a-f]{64}$') { $failures.Add("invalid observed UEFI image SHA-256: $($image.path)") }
}
$externalCommit = [string]$manifest.externalExport.commit
$externalHashManifest = [string]$manifest.externalExport.hashManifest
if (-not [string]::IsNullOrWhiteSpace($externalCommit) -and $externalCommit -notmatch '^[0-9a-f]{40}$') {
    $failures.Add('external UEFI export commit is not a full SHA-1')
}
if (-not [string]::IsNullOrWhiteSpace($externalHashManifest)) {
    if ($externalHashManifest -match $forbidden) { $failures.Add("forbidden external hash manifest path: $externalHashManifest") }
    elseif (-not (Test-ContainedPath $Workspace $externalHashManifest)) { $failures.Add("external hash manifest escapes workspace: $externalHashManifest") }
    elseif (-not (Test-Path -LiteralPath (Join-Path $Workspace ($externalHashManifest -replace '/', '\')) -PathType Leaf)) {
        $failures.Add("missing external export hash manifest: $externalHashManifest")
    }
}
$uefi = @($registry.modules | Where-Object { $_.id -eq [string]$manifest.moduleId }) | Select-Object -First 1
if ($null -eq $uefi) { $failures.Add("missing registry module: $($manifest.moduleId)") }
if ($null -ne $uefi) {
    if ([string]$uefi.authorityState -ne 'external') { $failures.Add("UEFI authorityState is not external: $($uefi.authorityState)") }
    if (-not [string]::IsNullOrWhiteSpace([string]$uefi.canonicalPath)) { $failures.Add("external UEFI module has canonicalPath: $($uefi.canonicalPath)") }
}

$checked = 0
foreach ($module in @($uefi) + @($registry.modules | Where-Object { $_.id -eq 'uefi.pcieinitdxe' })) {
    if ($null -eq $module) { continue }
    foreach ($entry in @($module.paths | Where-Object { $_.role -in @('stale-copy', 'release-slice', 'experiment') })) {
        $relative = [string]$entry.path
        $checked++
        if ($relative -match $forbidden) { $failures.Add("forbidden path in UEFI registry: $relative"); continue }
        if (-not (Test-Path -LiteralPath (Join-Path $Workspace ($relative -replace '/', '\')))) {
            $failures.Add("missing local UEFI boundary path: $relative")
        }
    }
}

if ($failures.Count -gt 0) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$($_)" }
    exit 2
}

$ready = (-not [string]::IsNullOrWhiteSpace([string]$manifest.externalExport.commit)) -and
    ([string]$manifest.externalExport.commit -match '^[0-9a-f]{40}$') -and
    (-not [string]::IsNullOrWhiteSpace([string]$manifest.externalExport.hashManifest)) -and
    (Test-Path -LiteralPath (Join-Path $Workspace ([string]$manifest.externalExport.hashManifest -replace '/', '\')) -PathType Leaf)
$result = if ($ready) { 'READY_FOR_REVIEW' } else { 'BLOCKED' }
if (($ready -and [string]$manifest.status -ne 'ready-for-review') -or (-not $ready -and [string]$manifest.status -ne 'blocked-external-export-metadata')) {
    $failures.Add("UEFI migration status does not match export readiness: status=$($manifest.status), ready=$ready")
}
if ($failures.Count -gt 0) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$($_)" }
    exit 2
}
Write-Output "Result=$result"
Write-Output "ReadyForReview=$ready"
Write-Output "LocalBoundaryPathsChecked=$checked"
Write-Output "ExternalAuthority=$($manifest.authority)"
Write-Output "ExecutionState=$($manifest.executionState)"
Write-Output "ObservedBaselineCommit=$($baseline.commit)"
Write-Output "ObservedUefiImages=$($imageEvidence.Count)"
Write-Output "ObservedUefiImageHashMatches=$imageHashMatches"
if (-not $ready) { Write-Output 'Reason=external export commit/hashManifest metadata is missing' }
if ($RequireReady -and -not $ready) { exit 2 }
