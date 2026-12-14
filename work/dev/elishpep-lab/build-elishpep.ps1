# Native Windows build of elishpep-lab (ARM64, WDM), clang-cl + lld-link.
# Output is UNSIGNED: out\elishpep-lab.unsigned.sys (+ .pdb/.map).
# WDK/SDK: uses an already-extracted tree (local .\winsdk, then the
# elishpcie-gpio20 sandbox), otherwise extracts the three nupkgs from
# C:\elish-pc\data\share\winsdk into .\winsdk (read-only source, local copy).
param(
    [string]$OutDir = (Join-Path $PSScriptRoot 'out'),
    [string]$Log    = (Join-Path $PSScriptRoot 'build.log')
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$src  = Join-Path $root 'src'
$V    = '10.0.28000.0'

function Find-Winsdk {
    $candidates = @(
        (Join-Path $root 'winsdk'),
        'C:\elish-pc\work\dev\elishpcie-gpio20\winsdk'
    )
    foreach ($c in $candidates) {
        if (Test-Path (Join-Path $c 'microsoft.windows.wdk.arm64.10.0.28000.2526\c')) { return $c }
    }
    return $null
}

$wroot = Find-Winsdk
if (-not $wroot) {
    $nupkgDir = 'C:\elish-pc\data\share\winsdk'
    if (-not (Test-Path $nupkgDir)) { throw "WDK not found (no extracted tree, no $nupkgDir)" }
    $wroot = Join-Path $root 'winsdk'
    New-Item -ItemType Directory -Force $wroot | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    foreach ($n in Get-ChildItem $nupkgDir -Filter '*.nupkg') {
        $dest = Join-Path $wroot ([IO.Path]::GetFileNameWithoutExtension($n.Name))
        if (Test-Path (Join-Path $dest 'c')) { continue }
        $zip = [IO.Compression.ZipFile]::OpenRead($n.FullName)
        try { [IO.Compression.ZipFileExtensions]::ExtractToDirectory($zip, $dest) }
        finally { $zip.Dispose() }
    }
}

$wdk = Join-Path $wroot 'microsoft.windows.wdk.arm64.10.0.28000.2526\c'
$sdk = Join-Path $wroot 'microsoft.windows.sdk.cpp.10.0.28000.2957\c'

$clang = (Get-Command clang.exe -ErrorAction SilentlyContinue).Source
if (-not $clang -and (Test-Path 'C:\Program Files\LLVM\bin\clang.exe')) { $clang = 'C:\Program Files\LLVM\bin\clang.exe' }
$lld = (Get-Command lld-link.exe -ErrorAction SilentlyContinue).Source
if (-not $lld -and (Test-Path 'C:\Program Files\LLVM\bin\lld-link.exe')) { $lld = 'C:\Program Files\LLVM\bin\lld-link.exe' }
if (-not $clang -or -not $lld) { throw 'clang.exe / lld-link.exe not found' }

foreach ($d in @("$wdk\Include\$V\km", "$sdk\Include\$V\shared")) {
    if (-not (Test-Path $d)) { throw "not found: $d" }
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$objLpi = Join-Path $OutDir 'elishpep_lpi.obj'
$objLab = Join-Path $OutDir 'elishpep_lab.obj'
$sys    = Join-Path $OutDir 'elishpep-lab.unsigned.sys'
$pdb    = Join-Path $OutDir 'elishpep-lab.pdb'
$map    = Join-Path $OutDir 'elishpep-lab.map'

function Invoke-Tool([string]$exe, [string[]]$arguments, [string]$tag) {
    $cmdFile = Join-Path $OutDir "$tag.cmd"
    $logFile = Join-Path $OutDir "$tag.log"
    $quoted = @('"' + $exe + '"') + @($arguments | ForEach-Object { '"' + $_ + '"' })
    $line = ($quoted -join ' ') + ' > "' + $logFile + '" 2>&1'
    Set-Content -Path $cmdFile -Value @('@echo off', $line, 'exit /b %ERRORLEVEL%') -Encoding ascii
    & cmd.exe /d /c $cmdFile
    $code = $LASTEXITCODE
    $text = if (Test-Path $logFile) { Get-Content $logFile } else { @() }
    return [pscustomobject]@{ Code = $code; Output = $text }
}

Set-Content -Path $Log -Value '' -Encoding utf8
$all = @()
$all += "clang:    $clang"
$all += "lld-link: $lld"
$all += "WDK:      $wdk"
$all += "SDK:      $sdk"
$all += "source:   $(Join-Path $src 'elishpep_lpi.c')"
$all += "source:   $(Join-Path $src 'elishpep_lab.c')"
$all += "out:      $sys"
$all += ''

$common = @(
    '--driver-mode=cl', '--target=aarch64-pc-windows-msvc',
    '/c', '/kernel', '/GS-', '/O2', '/Zl', '/W3', '/Gy',
    '-Wno-ignored-pragma-intrinsic', '-Wno-microsoft-anon-tag',
    '-Wno-pragma-pack', '-Wno-unknown-pragmas', '-Wno-ignored-attributes',
    '-Wno-microsoft-enum-forward-reference', '-Wno-visibility',
    '-Wno-unused-but-set-variable',
    '-D_ARM64_', '-D_ARM64', '-DARM64', '-D_WIN64', '-D_WIN32_WINNT=0x0A00',
    '-DNTDDI_VERSION=0x0A000010', '-DPOOL_NX_OPTIN=1', '-D_KERNEL_MODE',
    "/I$wdk\Include\$V\km\crt", "/I$wdk\Include\$V\km",
    "/I$wdk\Include\$V\shared", "/I$sdk\Include\$V\shared"
)

Push-Location $src
try {
    $r = Invoke-Tool $clang ($common + @("/Fo$objLpi", 'elishpep_lpi.c')) 'clang-lpi'
    $all += $r.Output
    $all += "clang lpi exit: $($r.Code)"
    if ($r.Code -ne 0) {
        $all | Set-Content -Path $Log -Encoding utf8
        throw "clang (lpi) failed ($($r.Code)), see $Log"
    }

    $r = Invoke-Tool $clang ($common + @("/Fo$objLab", 'elishpep_lab.c')) 'clang-lab'
    $all += $r.Output
    $all += "clang lab exit: $($r.Code)"
    if ($r.Code -ne 0) {
        $all | Set-Content -Path $Log -Encoding utf8
        throw "clang (lab) failed ($($r.Code)), see $Log"
    }
} finally {
    Pop-Location
}

$largs = @(
    '/DRIVER', '/SUBSYSTEM:NATIVE,10.0', '/TSAWARE:NO', '/ENTRY:DriverEntry',
    '/MACHINE:ARM64', '/NODEFAULTLIB', '/RELEASE', '/OPT:REF',
    '/INCREMENTAL:NO', '/DEBUG', '/Brepro',
    "/PDB:$pdb", "/MAP:$map", "/OUT:$sys",
    $objLpi, $objLab,
    "$wdk\Lib\$V\km\ARM64\ntoskrnl.lib",
    "$wdk\Lib\$V\km\ARM64\hal.lib"
)
$r = Invoke-Tool $lld $largs 'lld'
$all += $r.Output
$all += "lld-link exit: $($r.Code)"
if ($r.Code -ne 0) {
    $all | Set-Content -Path $Log -Encoding utf8
    throw "lld-link failed ($($r.Code)), see $Log"
}

$sysForInf = Join-Path $OutDir 'elishpeplab.sys'
Copy-Item -Path $sys -Destination $sysForInf -Force
Copy-Item -Path (Join-Path $src 'elishpep-lab.inf') -Destination (Join-Path $OutDir 'elishpep-lab.inf') -Force

$hashSys = (Get-FileHash $sys -Algorithm SHA1).Hash
$hashLpi = (Get-FileHash (Join-Path $src 'elishpep_lpi.c') -Algorithm SHA1).Hash
$hashHdr = (Get-FileHash (Join-Path $src 'elishpep_lpi.h') -Algorithm SHA1).Hash
$hashLab = (Get-FileHash (Join-Path $src 'elishpep_lab.c') -Algorithm SHA1).Hash
$hashInf = (Get-FileHash (Join-Path $src 'elishpep-lab.inf') -Algorithm SHA1).Hash
$hashBld = (Get-FileHash (Join-Path $root 'build-elishpep.ps1') -Algorithm SHA1).Hash

$all += ''
$all += ("SYS: {0} bytes" -f (Get-Item $sys).Length)
$all += ("SHA1 SYS:    " + $hashSys)
$all += ("SHA1 lpi.c:  " + $hashLpi)
$all += ("SHA1 lpi.h:  " + $hashHdr)
$all += ("SHA1 lab.c:  " + $hashLab)
$all += ("SHA1 INF:    " + $hashInf)
$all += ("SHA1 build:  " + $hashBld)
$all | Set-Content -Path $Log -Encoding utf8

$sha = @(
    ("{0}  {1}" -f $hashSys.ToLower(), 'out/elishpep-lab.unsigned.sys'),
    ("{0}  {1}" -f $hashLpi.ToLower(), 'src/elishpep_lpi.c'),
    ("{0}  {1}" -f $hashHdr.ToLower(), 'src/elishpep_lpi.h'),
    ("{0}  {1}" -f $hashLab.ToLower(), 'src/elishpep_lab.c'),
    ("{0}  {1}" -f $hashInf.ToLower(), 'src/elishpep-lab.inf'),
    ("{0}  {1}" -f $hashBld.ToLower(), 'build-elishpep.ps1')
)
$sha | Set-Content -Path (Join-Path $root 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $root 'sha1.txt') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1.txt') -Encoding ascii
Copy-Item -Path $Log -Destination (Join-Path $OutDir 'build.log') -Force

# Quick structural verification (best effort; does not affect the build).
$verify = @()
$readobj = 'C:\Program Files\LLVM\bin\llvm-readobj.exe'
$pdbutil = 'C:\Program Files\LLVM\bin\llvm-pdbutil.exe'
if (Test-Path $readobj) {
    $verify += & $readobj --file-headers --coff-imports $sys 2>&1
}
if (Test-Path $pdbutil) {
    $verify += & $pdbutil dump -publics $pdb 2>&1 |
        Select-String -Pattern 'ElishPepLpiCounters|ElishPepLpiState|ElishPepLpiNotify|ElishPepLpiRegister|PoFxRegisterPlugin' |
        ForEach-Object { $_.Line }
}
$verify | Set-Content -Path (Join-Path $OutDir 'verify.txt') -Encoding utf8

$all | Write-Output
