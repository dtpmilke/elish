$ErrorActionPreference = 'Stop'
$base = $PSScriptRoot
$candidate = Join-Path $base 'BCD.candidate'
$work = Join-Path $base 'candidate-work'
$check = Join-Path $work "BCD-regcheck-$PID"
$key = "HKLM\ELISH_BCD_REGCHECK_$PID"
Start-Transcript -LiteralPath (Join-Path $base 'verify-bcd-candidate.log') -Force | Out-Null
try {
    foreach ($pair in @(@('objects-before.reg','objects-after.reg'),@('bcd-before.txt','bcd-after.txt'))) {
        if ((Get-FileHash (Join-Path $work $pair[0])).Hash -ne (Get-FileHash (Join-Path $work $pair[1])).Hash) {
            throw 'BCD objects or entries changed'
        }
    }
    Copy-Item -LiteralPath $candidate -Destination $check
    & reg.exe load $key $check
    if ($LASTEXITCODE -ne 0) { throw 'Candidate reload failed' }
    try {
        $description = & reg.exe query "$key\Description"
        if ($LASTEXITCODE -ne 0) { throw 'Description query failed' }
        $description
        foreach ($name in @('System','TreatAsSystem')) {
            if (-not ($description -match "^\s*$name\s+REG_DWORD\s+0x1\s*$")) { throw "Wrong persisted value: $name" }
        }
    } finally {
        & reg.exe unload $key
        if ($LASTEXITCODE -ne 0) { throw 'Candidate unload failed' }
    }
    "CANDIDATE_VERIFIED $((Get-FileHash -LiteralPath $candidate).Hash)"
} catch {
    "VERIFY_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
