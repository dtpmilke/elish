$ErrorActionPreference = 'Stop'
$dir = 'C:\elish-pc\work\tasks\bcd-local-fix-20261108'
$source = 'C:\elish-pc\work\runs\hive-20261108-afterboot\BCD.before-bootseq'
$bad = 'C:\elish-pc\work\runs\hive-20261108-afterboot\BCD'
$expectedSource = '68c0e218fa7f6c3ca98d3363702ccb11da68c0bdb48fbda033ccee8f0d842840'
$expectedBad = 'ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460'
$candidate = Join-Path $dir 'BCD.fixed'
$result = [ordered]@{ success=$false; scope='LOCAL COPY ONLY'; candidate=$candidate }
function Assert-Originals {
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLower() -ne $expectedSource) { throw 'SOURCE HASH MISMATCH' }
    if ((Get-FileHash -LiteralPath $bad -Algorithm SHA256).Hash.ToLower() -ne $expectedBad) { throw 'BAD BCD HASH MISMATCH' }
}
function Invoke-Bcd([string[]]$BcdArgs, [string]$LogName) {
    $lines = & "$env:SystemRoot\System32\bcdedit.exe" @BcdArgs 2>&1
    $rc = $LASTEXITCODE
    $lines | Out-File -LiteralPath (Join-Path $dir $LogName) -Encoding utf8
    if ($rc -ne 0) { throw "BCDEDIT FAILED rc=$rc log=$LogName" }
}
try {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'ADMIN REQUIRED' }
    Assert-Originals
    if (Test-Path -LiteralPath $candidate) { throw 'REFUSE OVERWRITE CANDIDATE' }
    Copy-Item -LiteralPath $source -Destination $candidate
    if ((Get-FileHash -LiteralPath $candidate -Algorithm SHA256).Hash.ToLower() -ne $expectedSource) { throw 'COPY HASH MISMATCH' }
    Invoke-Bcd -BcdArgs @('/store',$candidate,'/enum','all','/v') -LogName 'enum-before.txt'
    Invoke-Bcd -BcdArgs @('/store',$candidate,'/bootsequence','{69680f4d-d8d9-11f1-a795-000000005aad}') -LogName 'set-bootsequence.txt'
    Invoke-Bcd -BcdArgs @('/store',$candidate,'/enum','all','/v') -LogName 'enum-after.txt'
    Assert-Originals
    $result.success=$true
    $result.sha256=(Get-FileHash -LiteralPath $candidate -Algorithm SHA256).Hash.ToLower()
} catch {
    $result.error=$_.Exception.Message
} finally {
    try { Assert-Originals; $result.originalsUnchanged=$true } catch { $result.originalsUnchanged=$false; $result.success=$false }
    $result | ConvertTo-Json -Depth 5 | Out-File -LiteralPath (Join-Path $dir 'prepare-result.json') -Encoding utf8
}
if (-not $result.success) { exit 1 }
exit 0
