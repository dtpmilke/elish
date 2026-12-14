[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$registryPath = Join-Path $taskRoot 'SOURCE-REGISTRY.json'
$registry = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json

if ($registry.schema -ne 1) {
    throw "Unsupported registry schema: $($registry.schema)"
}

$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'
$missing = [System.Collections.Generic.List[string]]::new()
$forbiddenHits = [System.Collections.Generic.List[string]]::new()
$escapeHits = [System.Collections.Generic.List[string]]::new()
$mismatches = [System.Collections.Generic.List[string]]::new()
$classViolations = [System.Collections.Generic.List[string]]::new()
$authorityViolations = [System.Collections.Generic.List[string]]::new()
$verifierCatalogViolations = [System.Collections.Generic.List[string]]::new()
$authorityStates = @('unresolved', 'documented-source', 'candidate-unresolved', 'candidate-with-public-export', 'release-slice', 'active-investigation', 'external', 'policy-gate')
$canonicalStates = @('documented-source', 'candidate-with-public-export', 'release-slice')
$classCounts = @{}
$checked = 0
$containmentChecked = 0

function Test-ContainedPath([string]$base, [string]$relative) {
    $basePrefix = ([System.IO.Path]::GetFullPath($base)).TrimEnd('\') + '\'
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $base ($relative -replace '/', '\')))
    return $candidate.StartsWith($basePrefix, [System.StringComparison]::OrdinalIgnoreCase)
}

function Resolve-Class([string]$relative) {
    $normalized = (($relative -replace '\\', '/').TrimEnd('/') + '/')
    foreach ($rule in $registry.classPolicy.prefixes) {
        if ($normalized.StartsWith([string]$rule.prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
            return [string]$rule.class
        }
    }
    return $null
}

foreach ($module in $registry.modules) {
    $state = [string]$module.authorityState
    if ($authorityStates -notcontains $state) {
        $authorityViolations.Add("$($module.id): unknown authorityState $state")
    }
    $canonical = $module.canonicalPath
    $hasCanonical = -not [string]::IsNullOrWhiteSpace([string]$canonical)
    if ($canonicalStates -contains $state -and -not $hasCanonical) {
        $authorityViolations.Add("$($module.id): $state requires canonicalPath")
    }
    if ($authorityStates -contains $state -and $canonicalStates -notcontains $state -and $hasCanonical) {
        $authorityViolations.Add("$($module.id): $state must not claim canonicalPath $canonical")
    }
    if ($hasCanonical -and @($module.paths | ForEach-Object { [string]$_.path }) -notcontains [string]$canonical) {
        $authorityViolations.Add("$($module.id): canonicalPath is not one of module paths: $canonical")
    }
    foreach ($entry in $module.paths) {
        $checked++
        $relative = [string]$entry.path
        $containmentChecked++
        if (-not (Test-ContainedPath $workspaceRoot $relative)) {
            $escapeHits.Add("$($module.id): $relative")
            continue
        }
        if ($relative -match $forbidden) {
            $forbiddenHits.Add("$($module.id): $relative")
            continue
        }
        $pathClass = Resolve-Class $relative
        if ($null -eq $pathClass) {
            $classViolations.Add("$($module.id): no class prefix for $relative")
        } else {
            if (-not $classCounts.ContainsKey($pathClass)) { $classCounts[$pathClass] = 0 }
            $classCounts[$pathClass]++
            $roleRule = $registry.classPolicy.roleClasses.PSObject.Properties[[string]$entry.role]
            if ($null -eq $roleRule) {
                $classViolations.Add("$($module.id): role has no class rule: $($entry.role)")
            } elseif (@($roleRule.Value) -notcontains $pathClass) {
                $classViolations.Add("$($module.id): role $($entry.role) is not allowed in class $pathClass ($relative)")
            }
        }
        $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute)) {
            $missing.Add("$($module.id) [$($entry.role)]: $relative")
        }
    }
}

$equivalenceChecked = 0
foreach ($check in $registry.equivalenceChecks) {
    $equivalenceChecked++
    foreach ($relative in @([string]$check.left, [string]$check.right)) {
        $containmentChecked++
        if (-not (Test-ContainedPath $workspaceRoot $relative)) {
            $escapeHits.Add("$($check.label): $relative")
            continue
        }
        if ($relative -match $forbidden) {
            $forbiddenHits.Add("$($check.label): $relative")
        }
    }
    $leftPath = Join-Path $workspaceRoot ($check.left -replace '/', '\')
    $rightPath = Join-Path $workspaceRoot ($check.right -replace '/', '\')
    if (-not (Test-Path -LiteralPath $leftPath)) {
        $missing.Add("$($check.label) [equivalence-left]: $($check.left)")
        continue
    }
    if (-not (Test-Path -LiteralPath $rightPath)) {
        $missing.Add("$($check.label) [equivalence-right]: $($check.right)")
        continue
    }
    $leftHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $leftPath).Hash
    $rightHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $rightPath).Hash
    if ($leftHash -ne $rightHash) {
        $mismatches.Add("$($check.label): $($check.left) != $($check.right)")
    }
}

$registeredVerifierPaths = @($registry.modules | ForEach-Object { $_.paths } | Where-Object { [string]$_.path -like 'work/tasks/architecture-ordering-20261205/verify-*.ps1' } | ForEach-Object { [string]$_.path })
$actualVerifierPaths = @(Get-ChildItem -LiteralPath $taskRoot -Filter 'verify-*.ps1' -File | ForEach-Object { 'work/tasks/architecture-ordering-20261205/' + $_.Name })
foreach ($actualVerifier in $actualVerifierPaths) {
    if ($registeredVerifierPaths -notcontains $actualVerifier) { $verifierCatalogViolations.Add("verifier missing from registry: $actualVerifier") }
}
foreach ($registeredVerifier in $registeredVerifierPaths) {
    if ($actualVerifierPaths -notcontains $registeredVerifier) { $verifierCatalogViolations.Add("registered verifier missing from task slice: $registeredVerifier") }
}

$registeredTaskArtifacts = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($module in @($registry.modules)) {
    foreach ($entry in @($module.paths)) {
        $entryPath = [string]$entry.path
        if ($entryPath -match '^work/tasks/architecture-ordering-20261205/[^/]+\.(json|ps1|md)$' -and
            $entryPath -ne 'work/tasks/architecture-ordering-20261205/SOURCE-REGISTRY.json') {
            [void]$registeredTaskArtifacts.Add($entryPath)
        }
    }
}
$actualTaskArtifacts = @(Get-ChildItem -LiteralPath $taskRoot -File |
    Where-Object { $_.Name -ne 'SOURCE-REGISTRY.json' -and $_.Extension -in @('.json', '.ps1', '.md') } |
    ForEach-Object { 'work/tasks/architecture-ordering-20261205/' + $_.Name })
$nestedTaskArtifacts = @(Get-ChildItem -LiteralPath $taskRoot -Recurse -File |
    Where-Object {
        $_.DirectoryName -ne $taskRoot -and
        $_.FullName -notmatch '(?i)[\\/]quarantine[\\/]' -and
        $_.Extension -in @('.json', '.ps1', '.md')
    })
foreach ($nestedArtifact in $nestedTaskArtifacts) {
    $relativeNested = $nestedArtifact.FullName.Substring($workspaceRoot.Length + 1) -replace '\\', '/'
    $verifierCatalogViolations.Add("nested task artifact must be promoted to task root or quarantine: $relativeNested")
}
foreach ($actualArtifact in $actualTaskArtifacts) {
    if (-not $registeredTaskArtifacts.Contains($actualArtifact)) { $verifierCatalogViolations.Add("task artifact missing from registry: $actualArtifact") }
}
foreach ($registeredArtifact in $registeredTaskArtifacts) {
    if ($actualTaskArtifacts -notcontains $registeredArtifact) { $verifierCatalogViolations.Add("registered task artifact missing from task slice: $registeredArtifact") }
}

if ($forbiddenHits.Count -gt 0) {
    throw "Registry references forbidden zones:`n$($forbiddenHits -join "`n")"
}
if ($escapeHits.Count -gt 0) {
    throw "Registry paths escape workspace:`n$($escapeHits -join "`n")"
}
if ($missing.Count -gt 0) {
    throw "Registry has missing paths:`n$($missing -join "`n")"
}
if ($mismatches.Count -gt 0) {
    throw "Registry equivalence checks failed:`n$($mismatches -join "`n")"
}
if ($classViolations.Count -gt 0) {
    throw "Registry class policy failed:`n$($classViolations -join "`n")"
}
if ($authorityViolations.Count -gt 0) {
    throw "Registry authority policy failed:`n$($authorityViolations -join "`n")"
}
if ($verifierCatalogViolations.Count -gt 0) {
    throw "Registry verifier catalog failed:`n$($verifierCatalogViolations -join "`n")"
}

[pscustomobject]@{
    Result = 'PASS'
    Schema = $registry.schema
    Modules = @($registry.modules).Count
    PathsChecked = $checked
    EquivalenceChecks = $equivalenceChecked
    ContainmentChecks = $containmentChecked
    VerifierScripts = $actualVerifierPaths.Count
    VerifierCatalog = 'COMPLETE'
    TaskArtifactFiles = $actualTaskArtifacts.Count
    TaskArtifactCatalog = 'COMPLETE'
    NestedTaskArtifacts = $nestedTaskArtifacts.Count
    ClassPolicy = $registry.classPolicy.version
    AuthorityStates = (($registry.modules | ForEach-Object { "$($_.id):$($_.authorityState)" }) -join ',')
    ClassSummary = ($classCounts.GetEnumerator() | Sort-Object Name | ForEach-Object { "$($_.Name):$($_.Value)" }) -join ','
    Workspace = $workspaceRoot
}
