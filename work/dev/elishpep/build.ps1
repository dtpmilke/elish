# Native Windows build of elishpep (ARM64, WDM Processor PEP), clang-cl + lld-link.
# Output is UNSIGNED: out\elishpep.unsigned.sys (+ .pdb/.map).
# WDK/SDK: uses an already-extracted tree (local .\winsdk, then sibling sandboxes),
# otherwise extracts the nupkgs from C:\elish-pc\data\share\winsdk into .\winsdk.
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
        'C:\elish-pc\work\dev\elishpep-lab\winsdk',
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
$rc = (Get-Command llvm-rc.exe -ErrorAction SilentlyContinue).Source
if (-not $rc -and (Test-Path 'C:\Program Files\LLVM\bin\llvm-rc.exe')) { $rc = 'C:\Program Files\LLVM\bin\llvm-rc.exe' }
if (-not $clang -or -not $lld -or -not $rc) { throw 'clang.exe / lld-link.exe / llvm-rc.exe not found' }

foreach ($d in @("$wdk\Include\$V\km", "$sdk\Include\$V\shared")) {
    if (-not (Test-Path $d)) { throw "not found: $d" }
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$objHw  = Join-Path $OutDir 'elishpep_hw.obj'
$objPpm = Join-Path $OutDir 'elishpep_ppm.obj'
$objDrv = Join-Path $OutDir 'elishpep_drv.obj'
$res    = Join-Path $OutDir 'elishpep.res'
$sys    = Join-Path $OutDir 'elishpep.unsigned.sys'
$pdb    = Join-Path $OutDir 'elishpep.pdb'
$map    = Join-Path $OutDir 'elishpep.map'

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
$all += "source:   $(Join-Path $src 'elishpep_hw.c')"
$all += "source:   $(Join-Path $src 'elishpep_ppm.c')"
$all += "source:   $(Join-Path $src 'elishpep_drv.c')"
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
    $units = @(
        @{ Tag = 'clang-hw';  Src = 'elishpep_hw.c';  Obj = $objHw  },
        @{ Tag = 'clang-ppm'; Src = 'elishpep_ppm.c'; Obj = $objPpm },
        @{ Tag = 'clang-drv'; Src = 'elishpep_drv.c'; Obj = $objDrv }
    )
    foreach ($u in $units) {
        $r = Invoke-Tool $clang ($common + @("/Fo$($u.Obj)", $u.Src)) $u.Tag
        $all += $r.Output
        $all += "$($u.Tag) exit: $($r.Code)"
        if ($r.Code -ne 0) {
            $all | Set-Content -Path $Log -Encoding utf8
            throw "clang ($($u.Src)) failed ($($r.Code)), see $Log"
        }
    }

    $r = Invoke-Tool $rc @('/FO', $res, 'elishpep.rc') 'llvm-rc'
    $all += $r.Output
    $all += "llvm-rc exit: $($r.Code)"
    if ($r.Code -ne 0) {
        $all | Set-Content -Path $Log -Encoding utf8
        throw "llvm-rc (elishpep.rc) failed ($($r.Code)), see $Log"
    }
} finally {
    Pop-Location
}

$largs = @(
    '/DRIVER', '/SUBSYSTEM:NATIVE,10.0', '/TSAWARE:NO', '/ENTRY:DriverEntry',
    '/MACHINE:ARM64', '/NODEFAULTLIB', '/RELEASE', '/OPT:REF',
    '/INCREMENTAL:NO', '/DEBUG', '/Brepro',
    "/PDB:$pdb", "/MAP:$map", "/OUT:$sys",
    $objHw, $objPpm, $objDrv, $res,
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

$sysForInf = Join-Path $OutDir 'elishpep.sys'
Copy-Item -Path $sys -Destination $sysForInf -Force
Copy-Item -Path (Join-Path $src 'elishpep.inf') -Destination (Join-Path $OutDir 'elishpep.inf') -Force

$hashSys = (Get-FileHash $sys -Algorithm SHA1).Hash
$hashHdr = (Get-FileHash (Join-Path $src 'elishpep.h') -Algorithm SHA1).Hash
$hashHw  = (Get-FileHash (Join-Path $src 'elishpep_hw.c') -Algorithm SHA1).Hash
$hashPpm = (Get-FileHash (Join-Path $src 'elishpep_ppm.c') -Algorithm SHA1).Hash
$hashDrv = (Get-FileHash (Join-Path $src 'elishpep_drv.c') -Algorithm SHA1).Hash
$hashRc  = (Get-FileHash (Join-Path $src 'elishpep.rc') -Algorithm SHA1).Hash
$hashInf = (Get-FileHash (Join-Path $src 'elishpep.inf') -Algorithm SHA1).Hash
$hashBld = (Get-FileHash (Join-Path $root 'build.ps1') -Algorithm SHA1).Hash

$all += ''
$all += ("SYS: {0} bytes" -f (Get-Item $sys).Length)
$all += ("SHA1 SYS:    " + $hashSys)
$all += ("SHA1 hdr:    " + $hashHdr)
$all += ("SHA1 hw.c:   " + $hashHw)
$all += ("SHA1 ppm.c:  " + $hashPpm)
$all += ("SHA1 drv.c:  " + $hashDrv)
$all += ("SHA1 rc:     " + $hashRc)
$all += ("SHA1 INF:    " + $hashInf)
$all += ("SHA1 build:  " + $hashBld)
$all | Set-Content -Path $Log -Encoding utf8

$sha = @(
    ("{0}  {1}" -f $hashSys.ToLower(), 'out/elishpep.unsigned.sys'),
    ("{0}  {1}" -f $hashHdr.ToLower(), 'src/elishpep.h'),
    ("{0}  {1}" -f $hashHw.ToLower(),  'src/elishpep_hw.c'),
    ("{0}  {1}" -f $hashPpm.ToLower(), 'src/elishpep_ppm.c'),
    ("{0}  {1}" -f $hashDrv.ToLower(), 'src/elishpep_drv.c'),
    ("{0}  {1}" -f $hashRc.ToLower(),  'src/elishpep.rc'),
    ("{0}  {1}" -f $hashInf.ToLower(), 'src/elishpep.inf'),
    ("{0}  {1}" -f $hashBld.ToLower(), 'build.ps1')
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
        Select-String -Pattern 'g_ElishPep|ElishPepHw|ElishPepPpm|PoFxRegisterPlugin' |
        ForEach-Object { $_.Line }
}
$verify | Set-Content -Path (Join-Path $OutDir 'verify.txt') -Encoding utf8

$all | Write-Output
