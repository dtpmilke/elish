# Reproduce the ntoskrnl RVAs used by elishnt from the PDB.
#
# llvm-pdbutil prints public-symbol addresses as "<section>:<offset>" where the
# section number is the 1-based PDB/PE section index and the offset is decimal.
# The section headers in the PDB carry the PE virtual address, so:
#
#     RVA = section_virtual_address + offset
#
# Usage:
#   .\dump-rva.ps1 [-Pdb <ntkrnlmp.pdb>] [-KernelBase 0xfffff80116400000]
#
param(
    [string]$Pdb = 'C:\elish-pc\data\kd\sym\ntkrnlmp.pdb\7AE893B79C1948E20E2BF34293720B521\ntkrnlmp.pdb',
    [string]$KernelBase = '0xfffff80116400000',
    [string]$OutDir = (Join-Path $PSScriptRoot '..\evidence')
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Pdb)) { throw "PDB not found: $Pdb" }
New-Item -ItemType Directory -Force $OutDir | Out-Null

$pdbutil = (Get-Command llvm-pdbutil.exe -ErrorAction SilentlyContinue).Source
if (-not $pdbutil -and (Test-Path 'C:\Program Files\LLVM\bin\llvm-pdbutil.exe')) {
    $pdbutil = 'C:\Program Files\LLVM\bin\llvm-pdbutil.exe'
}
if (-not $pdbutil) { throw 'llvm-pdbutil.exe not found' }

$secFile = Join-Path $OutDir 'pdb-sections.txt'
$pubFile = Join-Path $OutDir 'pdb-publics.txt'
& $pdbutil dump --section-headers $Pdb > $secFile 2>&1
if ($LASTEXITCODE -ne 0) { throw "llvm-pdbutil dump --section-headers failed" }
& $pdbutil dump --publics $Pdb > $pubFile 2>&1
if ($LASTEXITCODE -ne 0) { throw "llvm-pdbutil dump --publics failed" }

$sections = @{}
$cur = 0
foreach ($line in Get-Content $secFile) {
    if ($line -match 'SECTION HEADER #(\d+)') {
        $cur = [int]$matches[1]
        $sections[$cur] = $null
    } elseif ($cur -gt 0 -and $line -match '^\s+([0-9A-Fa-f]+) virtual address') {
        $sections[$cur] = [Convert]::ToUInt32($matches[1], 16)
        $cur = 0
    }
}

$names = @(
    'PpmDripsStateIndex',
    'PopDeepSleepDisengageReasonMask',
    'PopPdcIdleResiliency',
    'PopDeepSleepIsEngaged',
    'PopDeepSleepIsEnabled',
    'PopPlatformAoAc',
    'PpmPlatformStates',
    'PpmIdleVetoBias',
    'PsInitialSystemProcess',
    'GUID_LOW_POWER_EPOCH'
)

$base = [Convert]::ToUInt64($KernelBase, 16)
$baseHdr = 'base+RVA (kd base 0x{0:X})' -f $base
"{0,-34} {1,-8} {2,-12} {3,-12} {4}" -f 'symbol', 'section', 'offset', 'RVA', $baseHdr
"{0,-34} {1,-8} {2,-12} {3,-12} {4}" -f ('-' * 34), ('-' * 8), ('-' * 12), ('-' * 12), ('-' * 18)

foreach ($n in $names) {
    $m = Select-String -Path $pubFile -Pattern ('`' + [regex]::Escape($n) + '`') -Context 0, 1 |
         Select-Object -First 1
    if (-not $m) {
        "{0,-34} NOT FOUND" -f $n
        continue
    }
    $addrLine = $m.Context.PostContext[0]
    if ($addrLine -notmatch 'addr = (\d+):(\d+)') {
        "{0,-34} NO ADDRESS ({1})" -f $n, $addrLine.Trim()
        continue
    }
    $seg = [int]$matches[1]
    $off = [int]$matches[2]
    if (-not $sections.ContainsKey($seg) -or $null -eq $sections[$seg]) {
        "{0,-34} BAD SECTION {1}" -f $n, $seg
        continue
    }
    $rva = [uint64]$sections[$seg] + [uint64]$off
    "{0,-34} {1,-8} 0x{2:X8}   0x{3:X8}   0x{4:X}" -f $n, $seg, $off, $rva, ($base + $rva)
}
