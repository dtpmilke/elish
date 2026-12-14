[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'AUDIO-PACKAGES.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

if ([int]$manifest.schema -ne 1) { [void]$failures.Add('unsupported schema') }
if ([string]$manifest.module -ne 'driver.audio') { [void]$failures.Add('wrong module') }
$module = @($registry.modules | Where-Object { [string]$_.id -eq 'driver.audio' }) | Select-Object -First 1
if ($null -eq $module) { [void]$failures.Add('driver.audio missing from SOURCE-REGISTRY') }

function Resolve-WorkspacePath([string]$relative) {
    Join-Path $workspace ($relative -replace '/', '\')
}

foreach ($pkg in @($manifest.packages)) {
    $root = Resolve-WorkspacePath ([string]$pkg.root)
    if (-not (Test-Path -LiteralPath $root -PathType Container)) {
        [void]$failures.Add("$($pkg.id): missing root $($pkg.root)")
    }
    if ([bool]$pkg.canonical) { [void]$failures.Add("$($pkg.id): package cannot claim canonical=true") }
    foreach ($evidence in @($pkg.lineageEvidence)) {
        if (-not (Test-Path -LiteralPath (Resolve-WorkspacePath ([string]$evidence)) -PathType Leaf)) {
            [void]$failures.Add("$($pkg.id): missing lineage evidence $evidence")
        }
    }
    $roles = @($pkg.files | ForEach-Object { [string]$_.role })
    if ([string]$pkg.kind -eq 'installable-package-candidate' -and @('inf','catalog','driver' | Where-Object { $roles -notcontains $_ }).Count -gt 0) {
        [void]$failures.Add("$($pkg.id): incomplete INF/CAT/SYS closure")
    }
    foreach ($file in @($pkg.files) + @($pkg.alternativeDrivers | Where-Object { $null -ne $_ })) {
        $absolute = Resolve-WorkspacePath ([string]$file.path)
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) {
            [void]$failures.Add("$($pkg.id): missing file $($file.path)")
            continue
        }
        $item = Get-Item -LiteralPath $absolute
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $absolute).Hash
        if ([int64]$file.size -ne [int64]$item.Length) { [void]$failures.Add("$($pkg.id): size drift $($file.path)") }
        if ([string]$file.sha256 -cne $actual) { [void]$failures.Add("$($pkg.id): hash drift $($file.path)") }
    }
}

foreach ($eq in @($manifest.equivalence)) {
    foreach ($relative in @($eq.paths)) {
        $absolute = Resolve-WorkspacePath ([string]$relative)
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) {
            [void]$failures.Add("$($eq.id): missing equivalence file $relative")
            continue
        }
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $absolute).Hash
        if ([string]$eq.sha256 -cne $actual) { [void]$failures.Add("$($eq.id): equivalence hash drift $relative") }
    }
}

$audioPaths = @($module.paths | ForEach-Object { [string]$_.path })
$packageBoundaries = @($module.paths | Where-Object { @('package-boundary','package-artifact') -contains [string]$_.role } | ForEach-Object { [string]$_.path })
foreach ($root in @($manifest.packages | ForEach-Object { [string]$_.root })) {
    if ($packageBoundaries -notcontains $root) { [void]$failures.Add("SOURCE-REGISTRY missing package boundary $root") }
}
foreach ($required in @(
    'work/tasks/architecture-ordering-20261205/AUDIO-PACKAGES.json',
    'work/tasks/architecture-ordering-20261205/verify-audio-packages.ps1'
)) {
    if ($audioPaths -notcontains $required) { [void]$failures.Add("SOURCE-REGISTRY missing audio package evidence $required") }
}

if ($failures.Count -gt 0) { throw "audio package provenance failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Packages = @($manifest.packages).Count
    ClosurePackages = @($manifest.packages | Where-Object { $_.closureComplete }).Count
    EquivalenceChecks = @($manifest.equivalence).Count
    CallersClaimed = 0
    DeploymentPerformed = $false
}
