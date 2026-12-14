# Offline check of the built .sys: GPIO20 active must be 0x3C3, GPIO20 inactive and
# GPIO79 must stay 0x201. Uses llvm-objdump on the already-built unsigned driver.
param(
    [string]$Sys = (Join-Path $PSScriptRoot 'out\elishpcie-gpio20.unsigned.sys'),
    [string]$Disasm = (Join-Path $PSScriptRoot 'out\elishpcie-gpio20.disasm.txt')
)

$ErrorActionPreference = 'Stop'
$objdump = (Get-Command llvm-objdump.exe -ErrorAction SilentlyContinue).Source
if (-not $objdump -and (Test-Path 'C:\Program Files\LLVM\bin\llvm-objdump.exe')) {
    $objdump = 'C:\Program Files\LLVM\bin\llvm-objdump.exe'
}
if (-not $objdump) { throw 'llvm-objdump.exe not found' }
if (-not (Test-Path $Sys)) { throw "not found: $Sys (run build.ps1 first)" }

& $objdump --triple=aarch64 -d $Sys | Set-Content -Path $Disasm -Encoding utf8
$lines = Get-Content $Disasm
$fail = 0

function Get-AddKind([int]$idx) {
    for ($j = $idx - 1; $j -ge [Math]::Max(0, $idx - 12); $j--) {
        if ($lines[$j] -match '#0x14, lsl #12') { return 'GPIO20' }
        if ($lines[$j] -match '#0x4f, lsl #12') { return 'GPIO79' }
    }
    return '?'
}

function Get-Uses([int]$idx, [string]$reg) {
    $uses = @()
    for ($j = $idx + 1; $j -lt $lines.Count; $j++) {
        if ($lines[$j] -match ("str\s+w{0}, \[" -f $reg)) { $uses += $j }
        if ($lines[$j] -match ("(mov|ldr|movk)\s+w{0}," -f $reg)) { break }
    }
    return $uses
}

Write-Output ("0x3c3 instructions: {0} (expected 3: GPIO20 active in PowerUp / mode 0x1000 / mode 0x100)" -f
    @($lines | Where-Object { $_ -match 'mov\s+w\d+, #0x3c3' }).Count)
$n3 = 0
for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -notmatch 'mov\s+w(\d+), #0x3c3') { continue }
    $n3++
    $reg = $matches[1]
    $uses = Get-Uses $i $reg
    $kinds = @($uses | ForEach-Object { Get-AddKind $_ })
    $ok = ($uses.Count -ge 1) -and ($kinds -notcontains 'GPIO79') -and ($kinds -contains 'GPIO20')
    if (-not $ok) { $fail++ }
    Write-Output ("  {0}  w{1} -> uses: {2}  {3}" -f $lines[$i].Trim(), $reg,
        (($uses | ForEach-Object { $lines[$_].Trim() }) -join ' ; '), $(if ($ok) { 'OK' } else { 'FAIL' }))
}

$n2 = 0
$low20 = 0
$low79 = 0
Write-Output '0x201 instructions (shared between GPIO20 low and GPIO79):'
for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -notmatch 'mov\s+w(\d+), #0x201') { continue }
    $n2++
    $reg = $matches[1]
    $uses = Get-Uses $i $reg
    $kinds = @($uses | ForEach-Object { Get-AddKind $_ })
    $low20 += @($kinds | Where-Object { $_ -eq 'GPIO20' }).Count
    $low79 += @($kinds | Where-Object { $_ -eq 'GPIO79' }).Count
    Write-Output ("  {0}  w{1} -> uses: {2}" -f $lines[$i].Trim(), $reg,
        (($uses | ForEach-Object { $lines[$_].Trim() }) -join ' ; '))
}
Write-Output ("0x201 total: {0}; GPIO20-low uses: {1} (expected 2); GPIO79 uses: {2} (expected >=1)" -f
    $n2, $low20, $low79)
if ($n3 -ne 3 -or $n2 -ne 4 -or $low20 -ne 2 -or $low79 -lt 1) { $fail++ }

Write-Output $(if ($fail -eq 0) { 'RESULT: OK' } else { "RESULT: FAIL ($fail)" })
exit $fail
