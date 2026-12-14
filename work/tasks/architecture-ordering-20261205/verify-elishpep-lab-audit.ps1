[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ELISHPEP-LAB-AUDIT.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'

function Check-Hash([object]$spec, [string]$label) {
    $relative = [string]$spec.path
    if ($relative -match $forbidden) { [void]$problems.Add("${label}: forbidden path"); return $null }
    $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { [void]$problems.Add("${label}: missing"); return $null }
    $item = Get-Item -LiteralPath $absolute
    if ($item.Length -ne [int64]$spec.size) { [void]$problems.Add("${label}: size mismatch") }
    if ((Get-FileHash -LiteralPath $absolute -Algorithm SHA1).Hash -ne [string]$spec.sha1) { [void]$problems.Add("${label}: SHA1 mismatch") }
    return $absolute
}

if ($manifest.schema -ne 1 -or [string]$manifest.module -ne 'driver.elishpep') { [void]$problems.Add('manifest schema/module mismatch') }
if ([string]$manifest.variant -ne 'elishpep-lab' -or [string]$manifest.authorityState -ne 'active-investigation') { [void]$problems.Add('variant/authority changed') }
if ([string]$manifest.callerStatus -ne 'no-runtime-caller-claimed') { [void]$problems.Add('caller status changed') }

foreach ($source in @($manifest.sourceFiles)) { [void](Check-Hash $source "source $($source.path)") }
$inf = Check-Hash $manifest.inf 'INF'
$build = Check-Hash $manifest.build 'build'
$output = Check-Hash $manifest.output 'unsigned output'
if ($inf) {
    $content = Get-Content -LiteralPath $inf -Raw
    foreach ($required in @($manifest.inf.requiredText)) { if (-not $content.Contains([string]$required)) { [void]$problems.Add("INF missing required text: $required") } }
}
if ($build) { if ((Get-Content -LiteralPath $build -Raw) -match '(?i)(signtool|Set-AuthenticodeSignature|makecat|sign\.ps1|/fd\s|/ac\s)') { [void]$problems.Add('build script contains signing flow') } }
$safeSource = Join-Path $workspaceRoot ([string]$manifest.safeDefault.sourcePath -replace '/', '\')
if (Test-Path -LiteralPath $safeSource -PathType Leaf) {
    $content = Get-Content -LiteralPath $safeSource -Raw
    foreach ($required in @($manifest.safeDefault.requiredText)) { if (-not $content.Contains([string]$required)) { [void]$problems.Add("safe-default source missing: $required") } }
} else { [void]$problems.Add('safe-default source missing') }
if (@($manifest.callers).Count -ne 0) { [void]$problems.Add('runtime callers must remain empty') }
if ([string]$manifest.executionPolicy.state -ne 'not-executed') { [void]$problems.Add('execution policy changed') }
foreach ($relative in @($manifest.executionPolicy.paths)) { [void](Check-Hash ([pscustomobject]@{path=$relative;sha1=(Get-FileHash (Join-Path $workspaceRoot ($relative -replace '/', '\')) -Algorithm SHA1).Hash;size=(Get-Item (Join-Path $workspaceRoot ($relative -replace '/', '\'))).Length}) "execution $relative") }

if ($problems.Count -gt 0) { throw "elishpep-lab audit failed:`n$($problems -join "`n")" }

[pscustomobject]@{ Result='PASS'; Module=$manifest.module; Variant=$manifest.variant; RuntimeCallers=@($manifest.callers).Count; ExecutionPolicy=$manifest.executionPolicy.state }
