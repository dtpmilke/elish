$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$source = Join-Path $project 'package-vm'
$output = Join-Path $PSScriptRoot 'package'
$kit = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
$kitVersion = '10.0.26100.0'
$inf = Join-Path $output 'ElishA6xxVm.inf'
$sys = Join-Path $output 'ElishA6xxVm.sys'
New-Item -ItemType Directory -Path $output -Force | Out-Null
$originalInf = Get-Content -LiteralPath (Join-Path $source 'ElishA6xxVm.inf') -Raw
if ($originalInf -notmatch 'ROOT\\ELISHA6XXVM' -or $originalInf -notmatch '0\.3\.0\.0') { throw 'Unexpected baseline INF.' }
$newInf = $originalInf.Replace('ROOT\ELISHA6XXVM', 'PCI\VEN_1AF4&DEV_1050').Replace('0.3.0.0','0.4.0.0')
Set-Content -LiteralPath $inf -Value $newInf -Encoding Ascii
Copy-Item -LiteralPath (Join-Path $source 'ElishA6xxVm.sys') -Destination $sys -Force
if ((Get-FileHash -LiteralPath $sys).Hash -ne '3B2E295590A2DC27567EF1CA8BDB3185417A8D862649A071C131F267C8811002') {
    throw 'Unexpected v0.3 AMD64 SYS hash.'
}
$infverif = Join-Path $kit "Tools\$kitVersion\x64\InfVerif.exe"
foreach ($mode in @('/w', '/h')) {
    & $infverif $mode $inf
    if ($LASTEXITCODE) { throw "InfVerif $mode failed." }
}
& (Join-Path $kit "bin\$kitVersion\x86\Inf2Cat.exe") "/driver:$output" /os:10_GE_X64
if ($LASTEXITCODE) { throw 'Inf2Cat failed.' }
Copy-Item -LiteralPath (Join-Path $kit "bin\$kitVersion\x64\signtool.exe") -Destination $output -Force
Get-FileHash -LiteralPath $inf,$sys,(Join-Path $output 'ElishA6xxVm.cat') | Format-List Path,Hash
