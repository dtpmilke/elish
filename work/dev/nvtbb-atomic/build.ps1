# Native Windows build of nvtbb-atomic (ARM64, KMDF), clang-cl + lld-link.
# Same toolchain/flags as thermal-ctl3\build-tc3.ps1; no signing here.
# WDK/SDK are read from the already-extracted tree in elishpcie-gpio20 (read-only).
param(
    [string]$OutDir = (Join-Path $PSScriptRoot 'out'),
    [string]$Log    = (Join-Path $PSScriptRoot 'build.log')
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$V    = '10.0.28000.0'
$KMDF = '1.17'

$wroot = 'C:\elish-pc\work\dev\elishpcie-gpio20\winsdk'
$wdk   = Join-Path $wroot 'microsoft.windows.wdk.arm64.10.0.28000.2526\c'
$sdk   = Join-Path $wroot 'microsoft.windows.sdk.cpp.10.0.28000.2957\c'

foreach ($d in @("$wdk\Include\$V\km", "$sdk\Include\$V\shared",
                 "$wdk\Lib\wdf\kmdf\ARM64\$KMDF", "$wdk\Lib\$V\km\ARM64")) {
    if (-not (Test-Path $d)) { throw "not found: $d" }
}

$clang = (Get-Command clang.exe -ErrorAction SilentlyContinue).Source
if (-not $clang -and (Test-Path 'C:\Program Files\LLVM\bin\clang.exe')) { $clang = 'C:\Program Files\LLVM\bin\clang.exe' }
$lld = (Get-Command lld-link.exe -ErrorAction SilentlyContinue).Source
if (-not $lld -and (Test-Path 'C:\Program Files\LLVM\bin\lld-link.exe')) { $lld = 'C:\Program Files\LLVM\bin\lld-link.exe' }
$ar = (Get-Command llvm-ar.exe -ErrorAction SilentlyContinue).Source
if (-not $ar -and (Test-Path 'C:\Program Files\LLVM\bin\llvm-ar.exe')) { $ar = 'C:\Program Files\LLVM\bin\llvm-ar.exe' }
$objcopy = (Get-Command llvm-objcopy.exe -ErrorAction SilentlyContinue).Source
if (-not $objcopy -and (Test-Path 'C:\Program Files\LLVM\bin\llvm-objcopy.exe')) { $objcopy = 'C:\Program Files\LLVM\bin\llvm-objcopy.exe' }
if (-not $clang -or -not $lld -or -not $ar -or -not $objcopy) { throw 'clang/lld-link/llvm-ar/llvm-objcopy not found' }

New-Item -ItemType Directory -Force $OutDir | Out-Null
$objNvt = Join-Path $OutDir 'nvtbb.obj'
$objStub = Join-Path $OutDir 'stubs.obj'
$sys = Join-Path $OutDir 'nvtbb-atomic.unsigned.sys'
$map = Join-Path $OutDir 'nvtbb-atomic.map'
$wde = Join-Path $OutDir 'wde'
$wdfEntry = Join-Path $wdk "Lib\wdf\kmdf\ARM64\$KMDF\wdfdriverentry.lib"
$wdfLdr   = Join-Path $wdk "Lib\wdf\kmdf\ARM64\$KMDF\wdfldr.lib"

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

$defs = @(
    '-DNVT_RELEASE', '-DNVT_FIX_D0', '-DNVT_FIX_DISP', '-DNVT_FIX_ATOMIC', '-DNVT_FIX_IDLEPOLL',
    '-DNVT_WDT_FRAMES=11', '-DNVT_PAGE_DELAY_US=150', '-DNVT_SPI_TIMING=1'
)
$incs = @(
    "/I$wdk\Include\$V\km\crt", "/I$wdk\Include\$V\km", "/I$wdk\Include\$V\shared",
    "/I$sdk\Include\$V\shared", "/I$wdk\Include\wdf\kmdf\$KMDF"
)
$common = @(
    '--driver-mode=cl', '--target=aarch64-pc-windows-msvc',
    '/c', '/kernel', '/GS-', '/O2', '/Zl', '/W3', '/Gy',
    '-Wno-ignored-pragma-intrinsic', '-Wno-microsoft-anon-tag', '-Wno-pragma-pack', '-Wno-unknown-pragmas',
    '-D_ARM64_', '-D_ARM64', '-DARM64', '-D_WIN64', '-DWINNT=1', '-D_WIN32_WINNT=0x0A00',
    '-DNTDDI_VERSION=0x0A000010', '-DKMDF_VERSION_MAJOR=1', '-DKMDF_VERSION_MINOR=17',
    '-DPOOL_NX_OPTIN=1', '-D_KERNEL_MODE'
) + $incs + $defs

Set-Content -Path $Log -Value '' -Encoding utf8
$all = @()
$all += "clang:    $clang"
$all += ((& $clang --version | Out-String).Trim())
$all += "lld-link: $lld"
$all += ((& $lld --version | Out-String).Trim())
$all += "WDK:      $wdk"
$all += "SDK:      $sdk"
$all += "source:   $(Join-Path $root 'nvtbb.c')"
$all += "out:      $sys"
$all += "defs:     $($defs -join ' ')"
$all += ''

Push-Location $root
try {
    $r = Invoke-Tool $clang ($common + @("/Fo$objNvt", 'nvtbb.c')) 'clang-nvtbb'
    $all += $r.Output
    $all += "clang nvtbb exit: $($r.Code)"
    if ($r.Code -ne 0) { $all | Set-Content -Path $Log -Encoding utf8; throw "clang nvtbb failed ($($r.Code)), see $Log" }

    $r = Invoke-Tool $clang ($common + @("/Fo$objStub", 'stubs.c')) 'clang-stubs'
    $all += $r.Output
    $all += "clang stubs exit: $($r.Code)"
    if ($r.Code -ne 0) { $all | Set-Content -Path $Log -Encoding utf8; throw "clang stubs failed ($($r.Code)), see $Log" }
} finally {
    Pop-Location
}

# wdfdriverentry.lib is MSVC-built: .impcall/.chks64 (LNK_INFO) are not discarded by lld-link.
Remove-Item -Recurse -Force $wde -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $wde | Out-Null
Push-Location $wde
try {
    $r = Invoke-Tool $ar @('x', $wdfEntry) 'llvm-ar'
    $all += $r.Output
    $all += "llvm-ar exit: $($r.Code)"
    if ($r.Code -ne 0) { $all | Set-Content -Path $Log -Encoding utf8; throw "llvm-ar failed ($($r.Code)), see $Log" }
} finally {
    Pop-Location
}

Get-ChildItem $wde -Filter *.obj | ForEach-Object {
    $r = Invoke-Tool $objcopy @('--remove-section=.impcall', '--remove-section=.chks64', $_.FullName, $_.FullName) ('objcopy-' + $_.BaseName)
    $all += $r.Output
    $all += "llvm-objcopy $($_.Name) exit: $($r.Code)"
    if ($r.Code -ne 0) { $all | Set-Content -Path $Log -Encoding utf8; throw "llvm-objcopy failed ($($r.Code)), see $Log" }
}

$wdeObjs = @(Get-ChildItem $wde -Filter *.obj | ForEach-Object { $_.FullName })
$largs = @(
    '/DRIVER', '/TSAWARE:NO', '/SUBSYSTEM:NATIVE,10.0', '/ENTRY:NvtImageEntry', '/MACHINE:ARM64',
    '/NODEFAULTLIB', '/RELEASE', '/OPT:REF', '/SECTION:.data,RW',
    "/MAP:$map", "/OUT:$sys", $objNvt, $objStub
) + $wdeObjs + @(
    $wdfLdr,
    "$wdk\Lib\$V\km\ARM64\ntoskrnl.lib",
    "$wdk\Lib\$V\km\ARM64\hal.lib"
)
$r = Invoke-Tool $lld $largs 'lld-link'
$all += $r.Output
$all += "lld-link exit: $($r.Code)"
if ($r.Code -ne 0) { $all | Set-Content -Path $Log -Encoding utf8; throw "lld-link failed ($($r.Code)), see $Log" }

$hashSys = (Get-FileHash $sys -Algorithm SHA1).Hash
$hashSrc = (Get-FileHash (Join-Path $root 'nvtbb.c') -Algorithm SHA1).Hash
$hashBuild = (Get-FileHash (Join-Path $root 'build.ps1') -Algorithm SHA1).Hash

$all += ''
$all += ("SYS: {0} bytes" -f (Get-Item $sys).Length)
$all += ("SHA1 SYS:        " + $hashSys)
$all += ("SHA1 nvtbb.c:    " + $hashSrc)
$all += ("SHA1 build.ps1:  " + $hashBuild)
$all | Set-Content -Path $Log -Encoding utf8

$sha = @(
    ("{0}  {1}" -f $hashSys.ToLower(), $sys),
    ("{0}  {1}" -f $hashSrc.ToLower(), (Join-Path $root 'nvtbb.c')),
    ("{0}  {1}" -f $hashBuild.ToLower(), (Join-Path $root 'build.ps1'))
)
$sha | Set-Content -Path (Join-Path $root 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $root 'sha1.txt') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1.txt') -Encoding ascii
Copy-Item -Path $Log -Destination (Join-Path $OutDir 'build.log') -Force
$all | Write-Output
