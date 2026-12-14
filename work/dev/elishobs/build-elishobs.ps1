# Native Windows build of elishobs (ARM64, WDM, read-only observer).
# clang-cl + lld-link; same flags as ..\thermal-ctl3\build-tc3.ps1 and
# ..\aoss-stats\build.sh.  No signing here: output is *.unsigned.sys.
#
# WDK/SDK: uses an already-extracted tree if present (local .\winsdk, then the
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
$obj = Join-Path $OutDir 'elishobs.obj'
$sys = Join-Path $OutDir 'elishobs.unsigned.sys'
$map = Join-Path $OutDir 'elishobs.map'

# Run a native tool through a generated .cmd, redirecting both streams to a file.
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
$all += "source:   $(Join-Path $src 'elishobs.c')"
$all += "out:      $sys"
$all += ''

$cargs = @(
    '--driver-mode=cl', '--target=aarch64-pc-windows-msvc',
    '/c', '/kernel', '/GS-', '/O2', '/Zl', '/W3', '/Gy',
    '-Wno-ignored-pragma-intrinsic', '-Wno-microsoft-anon-tag', '-Wno-pragma-pack', '-Wno-unknown-pragmas',
    '-D_ARM64_', '-D_ARM64', '-DARM64', '-D_WIN64', '-D_WIN32_WINNT=0x0A00', '-DNTDDI_VERSION=0x0A000010',
    '-DPOOL_NX_OPTIN=1', '-D_KERNEL_MODE',
    "/I$wdk\Include\$V\km\crt", "/I$wdk\Include\$V\km", "/I$wdk\Include\$V\shared",
    "/I$sdk\Include\$V\shared",
    "/Fo$obj", 'elishobs.c'
)

Push-Location $src
try { $r = Invoke-Tool $clang $cargs 'clang' } finally { Pop-Location }
$all += $r.Output
$all += "clang exit: $($r.Code)"
if ($r.Code -ne 0) {
    $all | Set-Content -Path $Log -Encoding utf8
    throw "clang failed ($($r.Code)), see $Log"
}

$largs = @(
    '/DRIVER', '/SUBSYSTEM:NATIVE,10.0', '/TSAWARE:NO', '/ENTRY:DriverEntry', '/MACHINE:ARM64',
    '/NODEFAULTLIB', '/RELEASE', '/OPT:REF',
    "/MAP:$map", "/OUT:$sys", $obj,
    "$wdk\Lib\$V\km\ARM64\ntoskrnl.lib", "$wdk\Lib\$V\km\ARM64\hal.lib"
)
$r = Invoke-Tool $lld $largs 'lld'
$all += $r.Output
$all += "lld-link exit: $($r.Code)"
if ($r.Code -ne 0) {
    $all | Set-Content -Path $Log -Encoding utf8
    throw "lld-link failed ($($r.Code)), see $Log"
}

$hashSys = (Get-FileHash $sys -Algorithm SHA1).Hash
$hashSrc = (Get-FileHash (Join-Path $src 'elishobs.c') -Algorithm SHA1).Hash
$hashSh  = (Get-FileHash (Join-Path $root 'build-elishobs.ps1') -Algorithm SHA1).Hash

# Evidence: PE machine/subsystem and the exact imports (must be ntoskrnl/hal only).
$readobj = (Get-Command llvm-readobj.exe -ErrorAction SilentlyContinue).Source
if ($readobj) {
    $peLog = Join-Path $OutDir 'pe.txt'
    & $readobj --file-headers --coff-imports $sys > $peLog 2>&1
    $all += "llvm-readobj: $readobj"
    $all += "PE log:       $peLog"
    $all += Get-Content $peLog
}

$all += ''
$all += ("SYS: {0} bytes" -f (Get-Item $sys).Length)
$all += ("SHA1 SYS:    " + $hashSys)
$all += ("SHA1 source: " + $hashSrc)
$all += ("SHA1 build:  " + $hashSh)
$all | Set-Content -Path $Log -Encoding utf8

$sha = @(
    ("{0}  {1}" -f $hashSys.ToLower(), $sys),
    ("{0}  {1}" -f $hashSrc.ToLower(), (Join-Path $src 'elishobs.c')),
    ("{0}  {1}" -f $hashSh.ToLower(),  (Join-Path $root 'build-elishobs.ps1'))
)
$sha | Set-Content -Path (Join-Path $root 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $root 'sha1.txt') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1.txt') -Encoding ascii
Copy-Item -Path $Log -Destination (Join-Path $OutDir 'build.log') -Force
$all | Write-Output
