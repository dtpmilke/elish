[CmdletBinding()]
param(
    [switch]$RequireComplete
)

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$registryPath = Join-Path $taskRoot 'SOURCE-REGISTRY.json'
$ownershipPath = Join-Path $taskRoot 'MODULE-OWNERSHIP.json'
$registry = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json
$ownership = Get-Content -LiteralPath $ownershipPath -Raw | ConvertFrom-Json

if ($registry.schema -ne 1) {
    throw "Unsupported registry schema: $($registry.schema)"
}
if ($ownership.schema -ne 1) {
    throw "Unsupported ownership schema: $($ownership.schema)"
}

$requiredModuleFields = @('id', 'responsibility', 'authority', 'authorityState')
$sourceRoles = @('source', 'candidate-source', 'package-source', 'vendor-source', 'documented-tree')
$buildRoles = @('build', 'candidate-build', 'release-build')
$artifactRoles = @('release', 'release-build', 'release-slice')
$testRoles = @('offline-test')
$violations = [System.Collections.Generic.List[string]]::new()
$missingEvidence = [System.Collections.Generic.List[string]]::new()
$missingOwners = [System.Collections.Generic.List[string]]::new()
$missingLifecycle = [System.Collections.Generic.List[string]]::new()
$ids = @{}
$ownershipById = @{}
$expectedApprovalPolicy = @{
    ownerRequired = $true
    lifecycleRequired = $true
    pendingState = 'pending'
    approvedState = 'approved'
    pendingRequiresEmpty = $true
    approvedRequiresOwnerAndLifecycle = $true
}
foreach ($policyField in @($expectedApprovalPolicy.Keys)) {
    if ($ownership.approvalPolicy.$policyField -ne $expectedApprovalPolicy[$policyField]) {
        $violations.Add("approvalPolicy.$policyField must be $($expectedApprovalPolicy[$policyField])")
    }
}
$allowedOwnershipFields = @('moduleId', 'owner', 'lifecycle', 'approvalState')
foreach ($record in @($ownership.records)) {
    foreach ($fieldName in @($record.PSObject.Properties.Name)) {
        if ($allowedOwnershipFields -notcontains [string]$fieldName) {
            $violations.Add("ownership record has forbidden field $fieldName")
        }
    }
    $moduleId = [string]$record.moduleId
    if ([string]::IsNullOrWhiteSpace($moduleId)) {
        $violations.Add('ownership record missing moduleId')
        continue
    }
    if ($ownershipById.ContainsKey($moduleId)) {
        $violations.Add("duplicate ownership module id: $moduleId")
    } else {
        $ownershipById[$moduleId] = $record
    }
    if ([string]$record.approvalState -notin @('pending', 'approved')) {
        $violations.Add("${moduleId}: unsupported ownership approvalState $($record.approvalState)")
    } elseif ([string]$record.approvalState -eq 'pending') {
        if (-not [string]::IsNullOrWhiteSpace([string]$record.owner) -or -not [string]::IsNullOrWhiteSpace([string]$record.lifecycle)) {
            $violations.Add("${moduleId}: pending ownership record must have empty owner and lifecycle")
        }
    } elseif ([string]$record.approvalState -eq 'approved') {
        if ([string]::IsNullOrWhiteSpace([string]$record.owner) -or [string]::IsNullOrWhiteSpace([string]$record.lifecycle)) {
            $violations.Add("${moduleId}: approved ownership record requires owner and lifecycle")
        }
    }
}

foreach ($module in @($registry.modules)) {
    foreach ($field in $requiredModuleFields) {
        if ([string]::IsNullOrWhiteSpace([string]$module.$field)) {
            $violations.Add("$($module.id): missing required field $field")
        }
    }
    if ($ids.ContainsKey([string]$module.id)) {
        $violations.Add("duplicate module id: $($module.id)")
    } else {
        $ids[[string]$module.id] = $true
    }
    if (-not $ownershipById.ContainsKey([string]$module.id)) {
        $violations.Add("missing ownership record: $($module.id)")
    }
    $ownershipRecord = if ($ownershipById.ContainsKey([string]$module.id)) { $ownershipById[[string]$module.id] } else { $null }
    if ($null -eq $ownershipRecord -or [string]::IsNullOrWhiteSpace([string]$ownershipRecord.owner)) {
        $missingOwners.Add([string]$module.id)
    }
    if ($null -eq $ownershipRecord -or [string]::IsNullOrWhiteSpace([string]$ownershipRecord.lifecycle)) {
        $missingLifecycle.Add([string]$module.id)
    }

    $roles = @($module.paths | ForEach-Object { [string]$_.role })
    $hasSource = @($roles | Where-Object { $sourceRoles -contains $_ }).Count -gt 0
    $hasBuild = @($roles | Where-Object { $buildRoles -contains $_ }).Count -gt 0
    $hasArtifact = @($roles | Where-Object { $artifactRoles -contains $_ }).Count -gt 0
    $hasTest = @($roles | Where-Object { $testRoles -contains $_ }).Count -gt 0
    if (-not $hasSource -and [string]$module.authorityState -notin @('policy-gate', 'external')) {
        $missingEvidence.Add("$($module.id): source")
    }
    if (-not $hasBuild -and [string]$module.authorityState -notin @('policy-gate', 'external')) {
        $missingEvidence.Add("$($module.id): build")
    }
    if (-not $hasArtifact -and [string]$module.authorityState -notin @('policy-gate', 'external')) {
        $missingEvidence.Add("$($module.id): artifact")
    }
    if (-not $hasTest) {
        $missingEvidence.Add("$($module.id): offline-test")
    }
}

foreach ($ownershipId in @($ownershipById.Keys)) {
    if (-not $ids.ContainsKey([string]$ownershipId)) {
        $violations.Add("ownership record references unknown module: $ownershipId")
    }
}

if ($violations.Count -gt 0) {
    throw "Subsystem catalog structure failed:`n$($violations -join "`n")"
}
if ($RequireComplete -and ($missingEvidence.Count -gt 0 -or $missingOwners.Count -gt 0 -or $missingLifecycle.Count -gt 0)) {
    $details = @($missingEvidence | ForEach-Object { "evidence: $_" })
    $details += @($missingOwners | ForEach-Object { "owner: $_" })
    $details += @($missingLifecycle | ForEach-Object { "lifecycle: $_" })
    throw "Subsystem catalog is incomplete:`n$($details -join "`n")"
}

$ownerStatus = if ($missingOwners.Count -eq 0) { 'assigned' } else { 'explicitly pending approval' }
$lifecycleStatus = if ($missingLifecycle.Count -eq 0) { 'classified' } else { 'explicitly pending approval' }
[pscustomobject]@{
    Result = 'PASS'
    Mode = if ($RequireComplete) { 'require-complete' } else { 'inventory' }
    Modules = @($registry.modules).Count
    Paths = @($registry.modules | ForEach-Object { @($_.paths) }).Count
    MissingEvidence = $missingEvidence.Count
    OwnersAssigned = @($registry.modules).Count - $missingOwners.Count
    LifecycleFields = @($registry.modules).Count - $missingLifecycle.Count
    OwnershipRecords = @($ownership.records).Count
    OwnerStatus = $ownerStatus
    LifecycleStatus = $lifecycleStatus
    Registry = $registryPath
    OwnershipManifest = $ownershipPath
    OwnershipOverlay = 'PATH-FREE'
    Workspace = $workspaceRoot
}
