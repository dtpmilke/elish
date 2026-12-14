$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'upstream'
$expectedCommit = '54e1cb60bc25eb17b166ec2d8d2d2f81518449a4'
if ((& git -C $src rev-parse HEAD) -ne $expectedCommit -or (& git -C $src status --porcelain --untracked-files=no)) {
    throw 'Unexpected VirtIO source checkout.'
}
$wdk = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
$version = '10.0.26100.0'
$vs = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$out = Join-Path $PSScriptRoot 'build'
$package = Join-Path $PSScriptRoot 'package'
New-Item -ItemType Directory -Force $out,$package | Out-Null
$units = @(
    'VirtIO\VirtIOPCICommon.c', 'VirtIO\VirtIOPCILegacy.c', 'VirtIO\VirtIOPCIModern.c',
    'VirtIO\VirtIORing-Packed.c', 'VirtIO\VirtIORing.c',
    'viogpu\common\edid.cpp', 'viogpu\common\viogpu_idr.cpp', 'viogpu\common\viogpu_pci.cpp',
    'viogpu\common\viogpu_queue.cpp', 'viogpu\viogpudo\driver.cpp', 'viogpu\viogpudo\viogpudo.cpp',
    'viogpu\common\baseobj.cpp', 'viogpu\common\bitops.cpp'
) | ForEach-Object { Join-Path $src $_ }
$trace = Join-Path $wdk "bin\$version\x64\tracewpp.exe"
& $trace -km "-cfgdir:$wdk\bin\$version\WppConfig\Rev1" "-odir:$out" `
    "-scan:$src\viogpu\viogpudo\trace.h" ($units | Where-Object { $_ -like '*.cpp' })
if ($LASTEXITCODE) { throw "WPP failed: $LASTEXITCODE" }
$include = @(
    "$wdk\Include\$version\km", "$wdk\Include\$version\shared", "$wdk\Include\$version\um",
    "$src\VirtIO", "$src\viogpu\common", "$src\viogpu\shared", "$src\viogpu\viogpudo", $out
) | ForEach-Object { '/I"{0}"' -f $_ }
$define = '/D_AMD64_ /DAMD64 /D_WIN64 /DWINNT=1 /D_WIN32_WINNT=0x0A00 /DWINVER=0x0A00 /DNTDDI_VERSION=0x0A000010 /DVIOGPU_DOD=1 /DNTSTRSAFE_LIB'
$compile = foreach ($unit in $units) {
    $name = [IO.Path]::GetFileNameWithoutExtension($unit)
    'cl.exe /nologo /c /kernel /GS /O2 /Zl /W3 /Zi /Fd:"{0}\viogpudo-compile.pdb" {1} {2} "{3}" /Fo:"{0}\{4}.obj"' -f $out,$define,($include -join ' '),$unit,$name
}
$objects = ($units | ForEach-Object { '"{0}\{1}.obj"' -f $out,[IO.Path]::GetFileNameWithoutExtension($_) }) -join ' '
$libraries = @('ntoskrnl.lib','hal.lib','wmilib.lib','displib.lib','ntstrsafe.lib','bufferoverflowfastfailk.lib','libcntpr.lib') |
    ForEach-Object { '"{0}\Lib\{1}\km\x64\{2}"' -f $wdk,$version,$_ }
$sys = Join-Path $package 'viogpudo.sys'
$link = 'link.exe /nologo /DRIVER /SUBSYSTEM:NATIVE,10.0 /MACHINE:X64 /ENTRY:GsDriverEntry /NODEFAULTLIB /RELEASE /DEBUG:FULL /PDB:"{0}\viogpudo.pdb" /MAP:"{0}\viogpudo.map" /OUT:"{1}" {2} {3}' -f $out,$sys,$objects,($libraries -join ' ')
$cmd = @('call "{0}" -arch=x64 -host_arch=x64' -f $vs) + $compile + $link
$batch = Join-Path $out 'build-amd64.cmd'
$commands = @('@echo off')
foreach ($line in $cmd) { $commands += $line, 'if errorlevel 1 exit /b %errorlevel%' }
Set-Content -LiteralPath $batch -Value $commands -Encoding Ascii
& cmd.exe /d /c $batch
if ($LASTEXITCODE) { throw "AMD64 display-only build failed: $LASTEXITCODE" }

$sourceInf = Join-Path $src 'viogpu\viogpudo\viogpudo.inx'
$inf = Join-Path $package 'viogpudo.inf'
$content = (Get-Content -LiteralPath $sourceInf -Raw).Replace('NT$ARCH$', 'NTamd64.10.0...26100')
$content = $content.Replace('INX_PLATFORM_DRIVERS_DIR','13').Replace('_INX_SUBSYS_VENDOR_ID','1AF4')
$content = $content -replace '(?m), PCI\\VEN_1AF4&DEV_1050(?=\r?$)', ''
$content = $content.Replace('INX_PREFIX_VENDOR','Elish lab ').Replace('INX_COMPANY','Elish lab (virtio-win)')
$content = $content.Replace('09/05/2018, 1.01.01.0001','12/07/2026, 1.1.1.1')
$content = $content.Replace('INX_COPYRIGHT_1','Copyright 2019-2025 Red Hat, Inc. and/or its affiliates.').Replace(';INX_COPYRIGHT_2','; AMD64 QEMU lab package.')
if ($content -match 'INX_|\$ARCH\$' -or $content -notmatch 'PCI\\VEN_1AF4&DEV_1050&SUBSYS_11001AF4&REV_01') {
    throw 'Unexpected generated lab INF.'
}
Set-Content -LiteralPath $inf -Encoding Ascii -Value $content
$verify = Join-Path $wdk "Tools\$version\x64\InfVerif.exe"
& $verify /w $inf
if ($LASTEXITCODE) { throw "InfVerif failed: $LASTEXITCODE" }
& (Join-Path $wdk "bin\$version\x86\Inf2Cat.exe") "/driver:$package" /os:10_GE_X64 /uselocaltime
if ($LASTEXITCODE) { throw "Inf2Cat failed: $LASTEXITCODE" }
Copy-Item -LiteralPath "$src\viogpu\LICENSE" -Destination (Join-Path $package 'LICENSE-viogpu.txt') -Force
Copy-Item -LiteralPath "$src\VirtIO\LICENSE" -Destination (Join-Path $package 'LICENSE-virtio.txt') -Force
Copy-Item -LiteralPath (Join-Path $wdk "bin\$version\x64\signtool.exe") -Destination $package -Force
Get-FileHash -LiteralPath $sys,$inf,(Join-Path $package 'viogpudo.cat') | Format-List Path,Hash
Write-Output 'VIRTIO_DISPLAY_PACKAGE_READY'
