[CmdletBinding()]
param(
    [switch]$FailOnIncomplete
)

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ContractPath = Join-Path $TaskRoot 'WAVE-RT-CONTRACT.json'
$RegistryPath = Join-Path $TaskRoot 'SOURCE-REGISTRY.json'
$contract = Get-Content -LiteralPath $ContractPath -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath $RegistryPath -Raw | ConvertFrom-Json
$expectedDspKeys = @('DspEnable', 'DspMask', 'DspLife')
if ($contract.schema -ne 1) { throw "Unsupported WaveRT contract schema: $($contract.schema)" }
if ([string]$contract.status -notin @('unresolved', 'partial', 'complete')) { throw "Unsupported WaveRT contract status: $($contract.status)" }
if ($contract.canonicalClaim -ne $false) { throw 'WaveRT unresolved contract must not claim a canonical implementation' }
if ([string]$contract.executionState -ne 'not-executed') { throw "WaveRT audit executionState must remain not-executed: $($contract.executionState)" }
if ([string]$contract.status -eq 'unresolved' -and [string]::IsNullOrWhiteSpace([string]$contract.decisionRequired)) {
    throw 'Unresolved WaveRT contract requires decisionRequired'
}
foreach ($profileName in @('codeDefaults', 'documentedWorkingProfile')) {
    $profile = $contract.$profileName
    $profileKeys = @($profile.PSObject.Properties.Name)
    foreach ($key in $expectedDspKeys) {
        if ($profileKeys -notcontains $key -or [string]::IsNullOrWhiteSpace([string]$profile.$key)) {
            throw "WaveRT $profileName missing required profile field: $key"
        }
    }
    foreach ($key in $profileKeys) {
        if ($expectedDspKeys -notcontains [string]$key) { throw "WaveRT $profileName has unexpected profile field: $key" }
    }
}
$decisionIds = @{}
if (@($contract.decisionOptions).Count -lt 2) { throw 'WaveRT unresolved contract requires at least two decision options' }
foreach ($option in @($contract.decisionOptions)) {
    $optionId = [string]$option.id
    if ([string]::IsNullOrWhiteSpace($optionId) -or $decisionIds.ContainsKey($optionId)) { throw 'WaveRT decision options must have unique non-empty ids' }
    $decisionIds[$optionId] = $true
    if ([string]$option.status -ne 'unapproved') { throw "WaveRT decision option must remain unapproved: $optionId" }
    $optionKeys = @($option.profile.PSObject.Properties.Name)
    foreach ($key in $expectedDspKeys) { if ($optionKeys -notcontains $key -or [string]::IsNullOrWhiteSpace([string]$option.profile.$key)) { throw "WaveRT decision option missing profile field: $optionId/$key" } }
    if ([string]::IsNullOrWhiteSpace([string]$option.evidence)) { throw "WaveRT decision option missing evidence: $optionId" }
    $optionEvidence = Join-Path $Workspace ([string]$option.evidence -replace '/', '\')
    if (-not (Test-Path -LiteralPath $optionEvidence -PathType Leaf)) { throw "WaveRT decision option evidence missing: $($option.evidence)" }
}
if (@($contract.decisionAcceptance).Count -lt 3) { throw 'WaveRT decisionAcceptance must contain at least three conditions' }
$module = @($registry.modules | Where-Object { $_.id -eq [string]$contract.moduleId }) | Select-Object -First 1
if ($null -eq $module) { throw "Missing registry module: $($contract.moduleId)" }

$candidateRelative = @($module.paths | Where-Object { $_.role -eq [string]$contract.candidateSourceRole } | ForEach-Object { [string]$_.path }) | Select-Object -First 1
$packageRelatives = @($module.paths | Where-Object { $_.role -eq [string]$contract.packageSourceRole } | ForEach-Object { [string]$_.path })
$consumerRelatives = @($module.paths | Where-Object { $_.role -eq [string]$contract.consumerRole } | ForEach-Object { [string]$_.path })
if ([string]::IsNullOrWhiteSpace($candidateRelative) -or $packageRelatives.Count -eq 0) {
    throw "Registry does not expose required WaveRT candidate/package roles"
}

$Code = Join-Path $Workspace (Join-Path ($candidateRelative -replace '/', '\') 'dsp.h')
$InfSources = @($packageRelatives | ForEach-Object { Join-Path $Workspace ($_ -replace '/', '\') })
$ConsumerSources = @($consumerRelatives | ForEach-Object { Join-Path $Workspace ($_ -replace '/', '\') })

foreach ($path in @($Code) + $InfSources + $ConsumerSources) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing required audit input: $path"
    }
}

$codeText = Get-Content -LiteralPath $Code -Raw
$codeDefaults = [ordered]@{}
foreach ($property in $contract.codeDefaults.PSObject.Properties) {
    $codeDefaults[[string]$property.Name] = [string]$property.Value
}
$codePresent = @{}
$codeObserved = [ordered]@{}
$codeDefaultsMatch = $true
foreach ($name in $codeDefaults.Keys) {
    $pattern = 'RegGet\(c, L"{0}",\s*([^\)]+)\)' -f [regex]::Escape($name)
    $match = [regex]::Match($codeText, $pattern)
    $codePresent[$name] = $match.Success
    $codeObserved[$name] = if ($match.Success) { $match.Groups[1].Value.Trim() } else { '<missing>' }
    if (-not $match.Success -or $codeObserved[$name] -cne $codeDefaults[$name]) { $codeDefaultsMatch = $false }
}

$missingByInf = [ordered]@{}
$incomplete = -not $codeDefaultsMatch
foreach ($inf in $InfSources) {
    $text = Get-Content -LiteralPath $inf -Raw
    $missing = @($codeDefaults.Keys | Where-Object {
        $key = $_
        $text -notmatch "(?im)^\s*[^;\r\n]*\b$key\b"
    })
    $missingByInf[$inf] = $missing
    if ($missing.Count -gt 0) { $incomplete = $true }
}
$consumerConflicts = [ordered]@{}
foreach ($consumer in $ConsumerSources) {
    $text = Get-Content -LiteralPath $consumer -Raw
    $conflicts = @()
    if ($codeDefaults.Contains('DspLife') -and [string]$codeDefaults.DspLife -eq '1' -and $text -match '(?im)DspLife[^\r\n]*\bv\s*=\s*0\b') {
        $conflicts += 'DspLife=0 conflicts with code default DspLife=1'
    }
    $consumerConflicts[$consumer] = $conflicts
    if ($conflicts.Count -gt 0) { $incomplete = $true }
}

Write-Output ('Result={0}' -f $(if ($incomplete) { 'INCOMPLETE' } else { 'PASS' }))
Write-Output "Code=$Code"
Write-Output ('CodeDefaults=' + (($codeDefaults.GetEnumerator() | ForEach-Object { "$($_.Key):$($_.Value)" }) -join ','))
Write-Output ('CodeDefaultsFound=' + (($codePresent.GetEnumerator() | ForEach-Object { "$($_.Key):$($_.Value)" }) -join ','))
Write-Output ('CodeDefaultsObserved=' + (($codeObserved.GetEnumerator() | ForEach-Object { "$($_.Key):$($_.Value)" }) -join ','))
foreach ($entry in $missingByInf.GetEnumerator()) {
    Write-Output ('INF=' + $entry.Key)
    Write-Output ('Missing=' + $(if ($entry.Value.Count) { $entry.Value -join ',' } else { '<none>' }))
}
foreach ($entry in $consumerConflicts.GetEnumerator()) {
    Write-Output ('Consumer=' + $entry.Key)
    Write-Output ('Conflicts=' + $(if ($entry.Value.Count) { $entry.Value -join ',' } else { '<none>' }))
}

if ($FailOnIncomplete -and $incomplete) { exit 2 }
