[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$policyPath = Join-Path $taskRoot 'RELEASE-EXCLUSIONS.json'
$auditScriptPath = Join-Path $taskRoot 'audit-release-hygiene.ps1'
$policy = Get-Content -LiteralPath $policyPath -Raw | ConvertFrom-Json
$auditScript = Get-Content -LiteralPath $auditScriptPath -Raw
$problems = [System.Collections.Generic.List[string]]::new()

if ($policy.schema -ne 1) { [void]$problems.Add("unsupported schema: $($policy.schema)") }
if ([string]$policy.publicReleaseGate -ne 'manual-review-required') { [void]$problems.Add('public release gate must remain manual-review-required') }
$requiredZones = @('secrets/','backup/','work/runs/','work/dev/signed/')
foreach ($zone in $requiredZones) { if (@($policy.protectedZones | ForEach-Object { [string]$_ }) -notcontains $zone) { [void]$problems.Add("missing protected zone: $zone") } }

foreach ($term in $requiredTerms) { if (@($policy.forbiddenPathTerms | ForEach-Object { [string]$_ }) -notcontains $term) { [void]$problems.Add("missing forbidden path term: $term") } }
$requiredExt = @('.sys','.dll','.exe','.cat','.bin','.img','.efi','.rom','.mbn','.dtb','.aml','.fd','.cap','.fw','.zip','.7z','.cab','.pdb')
foreach ($ext in $requiredExt) { if (@($policy.binaryAndFirmwareExtensionsExcludedFromTextHeuristics | ForEach-Object { [string]$_ }) -notcontains $ext) { [void]$problems.Add("missing binary/firmware exclusion: $ext") } }
if ($auditScript -notmatch '\$Policy\.binaryAndFirmwareExtensionsExcludedFromTextHeuristics') { [void]$problems.Add('hygiene script must load binary/firmware exclusions from policy JSON') }
if (@($policy.limitations).Count -lt 3) { [void]$problems.Add('policy must document automation limitations') }
if ($problems.Count -gt 0) { throw "release exclusions policy failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Schema = $policy.schema
    ProtectedZones = @($policy.protectedZones).Count
    ForbiddenPathTerms = @($policy.forbiddenPathTerms).Count
    BinaryFirmwareExclusions = @($policy.binaryAndFirmwareExtensionsExcludedFromTextHeuristics).Count
    PublicReleaseGate = $policy.publicReleaseGate
    Scope = $policy.scope
}
