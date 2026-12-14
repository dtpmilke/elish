[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = $PSScriptRoot
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'LICENSE-BOUNDARY.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
$licenseFiles = [System.Collections.Generic.List[string]]::new()
$licenseHashByPath = @{}
$rootInventories = [System.Collections.Generic.List[object]]::new()
$allowedBoundaryRoles = @('release', 'vendor')
function Test-ContainedPath([string]$base, [string]$relative) {
    $basePrefix = ([System.IO.Path]::GetFullPath($base)).TrimEnd('\') + '\'
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $base ($relative -replace '/', '\')))
    return $candidate.StartsWith($basePrefix, [System.StringComparison]::OrdinalIgnoreCase)
}
$expectedCountsByRoot = @{}
if ([string]$manifest.boundaryMode -ne 'explicitly-separated') { $failures.Add('license boundaryMode must be explicitly-separated') }
$boundaryGroups = @($manifest.boundaryGroups)
if ($boundaryGroups.Count -ne @($manifest.roots).Count) { $failures.Add('boundaryGroups must cover every license root exactly once') }
$boundaryRoots = @{}
foreach ($group in $boundaryGroups) {
    $groupRoot = [string]$group.root
    if ([string]::IsNullOrWhiteSpace($groupRoot) -or $boundaryRoots.ContainsKey($groupRoot)) { $failures.Add('invalid or duplicate license boundary group root'); continue }
    $boundaryRoots[$groupRoot] = $true
    if (@($manifest.roots | Where-Object { [string]$_ -eq $groupRoot }).Count -ne 1) { $failures.Add("boundary group references unknown root: $groupRoot") }
    if ($allowedBoundaryRoles -notcontains [string]$group.role) { $failures.Add("unsupported license boundary role: $($group.role)") }
    if ([bool]$group.mergeAllowed) { $failures.Add("license boundary group allows merging: $groupRoot") }
}
foreach ($expectation in @($manifest.expectedLicenseFileCounts)) {
    $expectedRoot = [string]$expectation.root
    if ([string]::IsNullOrWhiteSpace($expectedRoot) -or $expectedCountsByRoot.ContainsKey($expectedRoot)) {
        $failures.Add('invalid or duplicate expected license root')
        continue
    }
    $expectedCount = 0
    if (-not [int]::TryParse([string]$expectation.count, [ref]$expectedCount) -or $expectedCount -lt 0) {
        $failures.Add("invalid expected license count: $expectedRoot")
        continue
    }
    $expectedCountsByRoot[$expectedRoot] = $expectedCount
}

foreach ($relativeRoot in @($manifest.roots)) {
    if ([string]$relativeRoot -match $forbidden) { $failures.Add("protected root in license manifest: $relativeRoot"); continue }
    if (-not (Test-ContainedPath $Workspace ([string]$relativeRoot))) { $failures.Add("license root escapes workspace: $relativeRoot"); continue }
    $root = Join-Path $Workspace ([string]$relativeRoot -replace '/', '\')
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { $failures.Add("missing license root: $relativeRoot"); continue }
    $rootFiles = @(Get-ChildItem -LiteralPath $root -Recurse -File -ErrorAction Stop | Where-Object { $_.Name -match '^(?i:LICENSE|LICENCE|NOTICE|COPYING|CONTRIBUTING)(\.|$)' })
    $rootInventories.Add([pscustomobject]@{ Root = [string]$relativeRoot; Count = $rootFiles.Count })
    if (-not $expectedCountsByRoot.ContainsKey([string]$relativeRoot)) {
        $failures.Add("missing expected license count: $relativeRoot")
    } elseif ($rootFiles.Count -ne [int]$expectedCountsByRoot[[string]$relativeRoot]) {
        $failures.Add("license inventory drift for ${relativeRoot}: expected $($expectedCountsByRoot[[string]$relativeRoot]), found $($rootFiles.Count)")
    }
    foreach ($file in $rootFiles) {
        $local = $file.FullName.Substring($Workspace.Length + 1) -replace '\\', '/'
        if ($local -match $forbidden) {
            $failures.Add("protected license path: $local")
        } else {
            [void]$licenseFiles.Add($local)
            $licenseHashByPath[$local] = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
}
foreach ($expectedRoot in @($expectedCountsByRoot.Keys)) {
    if (@($manifest.roots | Where-Object { [string]$_ -eq [string]$expectedRoot }).Count -eq 0) {
        $failures.Add("expected license count references unknown root: $expectedRoot")
    }
}

foreach ($required in @($manifest.requiredAttributions)) {
    $relative = [string]$required.path
    if ($relative -match $forbidden) { $failures.Add("protected attribution path: $relative"); continue }
    if (-not (Test-ContainedPath $Workspace $relative)) { $failures.Add("attribution path escapes workspace: $relative"); continue }
    $absolute = Join-Path $Workspace ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing attribution file: $relative"); continue }
    $text = Get-Content -LiteralPath $absolute -Raw
    foreach ($pattern in @($required.patterns)) {
        if ($text -notmatch [regex]::Escape([string]$pattern)) { $failures.Add("missing attribution '$pattern' in $relative") }
    }
}

if ($failures.Count -gt 0) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$($_)" }
    exit 2
}
$duplicateHashGroups = @($licenseHashByPath.GetEnumerator() | Group-Object Value | Where-Object { $_.Count -gt 1 })
$duplicateFiles = @($duplicateHashGroups | ForEach-Object { @($_.Group).Count } | Measure-Object -Sum).Sum

[pscustomobject]@{
    Result = 'PASS'
    Roots = @($manifest.roots).Count
    LicenseFilesFound = @($licenseFiles).Count
    RequiredAttributions = @($manifest.requiredAttributions).Count
    BoundaryMode = $manifest.boundaryMode
    SeparatedGroups = $boundaryGroups.Count
    RootInventory = @($rootInventories)
    DuplicateHashGroups = $duplicateHashGroups.Count
    DuplicateFiles = if ($null -eq $duplicateFiles) { 0 } else { [int]$duplicateFiles }
    DeletionCandidates = 0
    ManualReview = 'required'
    Scope = $manifest.scope
}
