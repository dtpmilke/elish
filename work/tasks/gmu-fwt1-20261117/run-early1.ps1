param([Parameter(Mandatory=$true)][string]$Tag)
$ErrorActionPreference='Stop'
$candidate=Join-Path $PSScriptRoot 'kd-initial-review/kd-prep-boot.candidate.ps1'
$preset=Join-Path $PSScriptRoot 'preset-early1.kd'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $candidate -Preset $preset -Fresh -NoGo -FirstStopTimeoutSeconds 240
if ($LASTEXITCODE -ne 0) { throw "KD prep failed $LASTEXITCODE; no observer/g sent" }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'observe-early1.ps1') -Tag $Tag -Seconds 600
if ($LASTEXITCODE -ne 0) { throw "Observer failed $LASTEXITCODE; inspect KD state" }
'FWT4_OBSERVE_FINISHED'
