[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$excluded = @('verify-patch-chain.ps1')
$files = @(Get-ChildItem -LiteralPath $taskRoot -Filter 'verify-*.ps1' -File |
    Where-Object { $excluded -notcontains $_.Name } | Sort-Object Name)
$results = [System.Collections.Generic.List[object]]::new()

foreach ($file in $files) {
    $hadError = $false
    $exitCode = 0
    $global:LASTEXITCODE = 0
    try {
        $null = & $file.FullName 2>&1
        $exitCode = [int]$LASTEXITCODE
    } catch {
        $hadError = $true
    }
    $results.Add([pscustomobject]@{
        Name = $file.Name
        Passed = (-not $hadError -and $exitCode -eq 0)
        ExitCode = $exitCode
        Threw = $hadError
    })
}

$failed = @($results | Where-Object { -not $_.Passed })
$summary = [pscustomobject]@{
    Result = if ($failed.Count -eq 0) { 'PASS' } else { 'FAIL' }
    Mode = 'offline-static'
    ExecutionState = 'host-only'
    VerifierCount = $files.Count
    PassedCount = @($results | Where-Object Passed).Count
    FailedCount = $failed.Count
    Failed = @($failed | ForEach-Object { $_.Name })
    Excluded = @($excluded)
    ExclusionReason = 'protected verifier reads work/dev/signed'
}
$summary | ConvertTo-Json -Compress
if ($failed.Count -gt 0) { exit 2 }
