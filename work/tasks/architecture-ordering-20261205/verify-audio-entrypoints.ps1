[CmdletBinding()]
param(
    [switch]$RequireComplete
)

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'AUDIO-ENTRYPOINTS.json'
$RegistryPath = Join-Path $TaskRoot 'SOURCE-REGISTRY.json'
$ContractPath = Join-Path $TaskRoot 'WAVE-RT-CONTRACT.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath $RegistryPath -Raw | ConvertFrom-Json
$contract = Get-Content -LiteralPath $ContractPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowed = @('historical-base', 'active-local-evidence', 'contract-incomplete', 'historical-package')
if ($contract.schema -ne 1) { $failures.Add("unsupported WaveRT contract schema: $($contract.schema)") }
if ([string]$contract.status -notin @('unresolved', 'partial', 'complete')) { $failures.Add("unsupported WaveRT contract status: $($contract.status)") }
if ($contract.canonicalClaim -ne $false) { $failures.Add('WaveRT contract must not claim a canonical implementation') }
if ([string]$contract.executionState -ne 'not-executed') { $failures.Add("WaveRT executionState must remain not-executed: $($contract.executionState)") }
if ([string]$contract.status -eq 'unresolved' -and [string]::IsNullOrWhiteSpace([string]$contract.decisionRequired)) { $failures.Add('unresolved WaveRT contract requires decisionRequired') }
$expectedDspKeys = @('DspEnable', 'DspMask', 'DspLife')
foreach ($profileName in @('codeDefaults', 'documentedWorkingProfile')) {
    $profile = $contract.$profileName
    $profileKeys = @($profile.PSObject.Properties.Name)
    foreach ($key in $expectedDspKeys) {
        if ($profileKeys -notcontains $key -or [string]::IsNullOrWhiteSpace([string]$profile.$key)) { $failures.Add("WaveRT $profileName missing required profile field: $key") }
    }
    foreach ($key in $profileKeys) {
        if ($expectedDspKeys -notcontains [string]$key) { $failures.Add("WaveRT $profileName has unexpected profile field: $key") }
    }
}
$decisionIds = @{}
if (@($contract.decisionOptions).Count -lt 2) { $failures.Add('WaveRT unresolved contract requires at least two decision options') }
foreach ($option in @($contract.decisionOptions)) {
    $optionId = [string]$option.id
    if ([string]::IsNullOrWhiteSpace($optionId) -or $decisionIds.ContainsKey($optionId)) { $failures.Add('WaveRT decision options must have unique non-empty ids'); continue }
    $decisionIds[$optionId] = $true
    if ([string]$option.status -ne 'unapproved') { $failures.Add("WaveRT decision option must remain unapproved: $optionId") }
    $optionKeys = @($option.profile.PSObject.Properties.Name)
    foreach ($key in $expectedDspKeys) { if ($optionKeys -notcontains $key -or [string]::IsNullOrWhiteSpace([string]$option.profile.$key)) { $failures.Add("WaveRT decision option missing profile field: $optionId/$key") } }
    if ([string]::IsNullOrWhiteSpace([string]$option.evidence)) { $failures.Add("WaveRT decision option missing evidence: $optionId") }
    elseif (-not (Test-Path -LiteralPath (Join-Path $Workspace ([string]$option.evidence -replace '/', '\')) -PathType Leaf)) { $failures.Add("WaveRT decision option evidence missing: $($option.evidence)") }
}
if (@($contract.decisionAcceptance).Count -lt 3) { $failures.Add('WaveRT decisionAcceptance must contain at least three conditions') }
$module = @($registry.modules | Where-Object { $_.id -eq [string]$contract.moduleId }) | Select-Object -First 1
if ($null -eq $module) { $failures.Add("missing registry module: $($contract.moduleId)") }

$candidateBuild = @($module.paths | Where-Object { $_.role -eq 'candidate-build' } | ForEach-Object { [string]$_.path }) | Select-Object -First 1
$candidateSource = @($module.paths | Where-Object { $_.role -eq [string]$contract.candidateSourceRole } | ForEach-Object { [string]$_.path }) | Select-Object -First 1
$packageRelatives = @($module.paths | Where-Object { $_.role -eq [string]$contract.packageSourceRole } | ForEach-Object { [string]$_.path })
$consumerRelatives = @($module.paths | Where-Object { $_.role -eq [string]$contract.consumerRole } | ForEach-Object { [string]$_.path })

if ($manifest.schema -ne 1) { $failures.Add("unsupported schema: $($manifest.schema)") }
foreach ($relative in (@($candidateBuild) + @($packageRelatives))) {
    if (-not (Test-Path -LiteralPath (Join-Path $Workspace ([string]$relative -replace '/', '\')) -PathType Leaf)) {
        $failures.Add("missing top-level path: $relative")
    }
}
foreach ($group in $manifest.groups) {
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
    if ($group.status -eq 'active-local-evidence' -and @($group.callers).Count -eq 0) {
        $failures.Add("active local group has no caller: $($group.id)")
    }
}

$dspPath = Join-Path $Workspace (Join-Path ($candidateSource -replace '/', '\') 'dsp.h')
if (-not (Test-Path -LiteralPath $dspPath -PathType Leaf)) { $failures.Add("missing candidate dsp header: $dspPath") }
$dsp = Get-Content -LiteralPath $dspPath -Raw
foreach ($expected in @('DspEnable', 'DspMask', 'DspLife')) {
    if ($dsp -notmatch [regex]::Escape($expected)) { $failures.Add("p3c missing code default: $expected") }
}
$packageFiles = @($packageRelatives | ForEach-Object { Join-Path $Workspace ($_ -replace '/', '\') })
$packageKeyFindings = 0
foreach ($p in $packageFiles) {
    $text = Get-Content -LiteralPath $p -Raw
    foreach ($key in @('DspEnable', 'DspMask', 'DspLife')) {
        if ($text -match [regex]::Escape($key)) { $packageKeyFindings++ }
    }
}
foreach ($consumerRelative in $consumerRelatives) {
    $consumerPath = Join-Path $Workspace ($consumerRelative -replace '/', '\')
    $consumerText = Get-Content -LiteralPath $consumerPath -Raw
    if ($consumerText -notmatch 'elishwav-p3c\.sys') { $failures.Add("consumer does not reference elishwav-p3c.sys: $consumerRelative") }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
if ($contract.status -eq 'complete' -and $packageKeyFindings -gt 0) {
    $contractStatus = 'PASS'
} elseif ($packageKeyFindings -eq 0) {
    $contractStatus = 'INCOMPLETE'
} else {
    $contractStatus = 'PARTIAL'
}
Write-Output 'StructuralResult=PASS'
Write-Output ('Groups=' + @($manifest.groups).Count)
Write-Output ('PackageKeyFindings=' + $packageKeyFindings)
Write-Output ('Result=' + $contractStatus)
Write-Output ('ContractStatus=' + $contractStatus)
if ($contractStatus -eq 'INCOMPLETE') {
    Write-Output 'Reason=package sources omit DspEnable,DspMask,DspLife'
} elseif ($contractStatus -eq 'PARTIAL') {
    Write-Output 'Reason=contract status remains unresolved or package values are not fully promoted'
}
if ($RequireComplete -and $contractStatus -ne 'PASS') { exit 2 }
