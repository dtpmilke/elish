$ErrorActionPreference = 'Stop'
$before = Join-Path $PSScriptRoot 'before-verified'
$work = Join-Path $PSScriptRoot 'candidate-work'
$candidate = Join-Path $PSScriptRoot 'BCD.candidate'
$hive = "HKLM\ELISH_BCD_CANDIDATE_$PID"
$report = Join-Path $PSScriptRoot 'prepare-bcd.log'

function Invoke-Reg([string[]]$Arguments) {
    $result = & reg.exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Registry command failed: $($Arguments[0])" }
    $result
}

Start-Transcript -LiteralPath $report -Force | Out-Null
try {
    foreach ($entry in Get-Content -LiteralPath (Join-Path $before 'SHA256SUMS')) {
        if ($entry -notmatch '^([0-9a-fA-F]{64})  (BCD(?:\.[a-zA-Z0-9_-]+)*)$') { throw 'Malformed backup manifest' }
        if ((Get-FileHash -LiteralPath (Join-Path $before $Matches[2])).Hash -ne $Matches[1]) { throw 'Backup hash mismatch' }
    }
    New-Item -ItemType Directory -Path $work | Out-Null
    foreach ($name in @('BCD','BCD.LOG','BCD.LOG1','BCD.LOG2')) {
        Copy-Item -LiteralPath (Join-Path $before $name) -Destination $work
    }
    $source = Join-Path $work 'BCD'
    $objectsBefore = Join-Path $work 'objects-before.reg'
    $objectsAfter = Join-Path $work 'objects-after.reg'
    $description = "$hive\Description"
    $enumBefore = & bcdedit.exe /store $source /enum all /v
    if ($LASTEXITCODE -ne 0) { throw 'Backup BCD failed enumeration' }
    $enumBefore | Set-Content -LiteralPath (Join-Path $work 'bcd-before.txt')
    Invoke-Reg @('load',$hive,$source)
    try {
        Invoke-Reg @('query',$description)
        Invoke-Reg @('export',"$hive\Objects",$objectsBefore,'/y')
        Invoke-Reg @('add',$description,'/v','System','/t','REG_DWORD','/d','1','/f')
        Invoke-Reg @('add',$description,'/v','TreatAsSystem','/t','REG_DWORD','/d','1','/f')
        Invoke-Reg @('query',$description)
        Invoke-Reg @('export',"$hive\Objects",$objectsAfter,'/y')
        if ((Get-FileHash -LiteralPath $objectsBefore).Hash -ne (Get-FileHash -LiteralPath $objectsAfter).Hash) {
            throw 'BCD boot objects changed'
        }
        Invoke-Reg @('save',$hive,$candidate)
    } finally { Invoke-Reg @('unload',$hive) }
    $probe = Join-Path $work 'BCD-probe'
    Copy-Item -LiteralPath $candidate -Destination $probe
    $enumAfter = & bcdedit.exe /store $probe /enum all /v
    if ($LASTEXITCODE -ne 0) { throw 'Candidate BCD failed enumeration' }
    $enumAfter | Set-Content -LiteralPath (Join-Path $work 'bcd-after.txt')
    if (Compare-Object $enumBefore $enumAfter -SyncWindow 0) { throw 'Boot entry output changed' }
    Invoke-Reg @('load',$hive,$probe)
    try {
        foreach ($name in @('System','TreatAsSystem')) {
            $value = Invoke-Reg @('query',$description,'/v',$name)
            if (-not ($value -match "^\s*$name\s+REG_DWORD\s+0x1\s*$")) { throw "Invalid persisted value: $name" }
        }
    } finally { Invoke-Reg @('unload',$hive) }
    "CANDIDATE_VERIFIED $((Get-FileHash -LiteralPath $candidate).Hash)"
} catch {
    "PREPARE_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
