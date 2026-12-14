param([ValidateSet('arm64','x64')][string]$Arch='arm64', [string]$OutFile,
      [ValidateSet('Production','TestWriter','TestReader','R16ClockReader','R17PacketReader')][string]$Mode='Production')
$ErrorActionPreference = 'Stop'
$sdk = (Resolve-Path "$PSScriptRoot/../../dev/elishpcie-gpio20/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c/Include/10.0.28000.0").Path
$vc = (Get-ChildItem "${env:ProgramFiles(x86)}/Microsoft Visual Studio/2019/BuildTools/VC/Tools/MSVC" -Directory |
       Sort-Object Name -Descending | Select-Object -First 1).FullName
$target = if ($Arch -eq 'arm64') {'aarch64-pc-windows-msvc'} else {'x86_64-pc-windows-msvc'}
$machine = if ($Arch -eq 'arm64') {'arm64'} else {'i386:x86-64'}
if (!$OutFile) { $OutFile = "$PSScriptRoot/etl-proof-$Arch.exe" }
if ($Mode -ne 'Production' -and ($Arch -ne 'x64' -or !($PSBoundParameters.ContainsKey('OutFile')))) {
    throw 'Host readers and test fixtures require x64 and an explicit output path'
}
$tmp = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N')))
try {
    $exports = @{
        kernel32=@('CompareStringOrdinal','ExitProcess','GetCommandLineW','GetLastError','GetStdHandle','lstrlenW','WriteFile')
        shell32=@('CommandLineToArgvW')
        advapi32=@('OpenTraceW','ProcessTrace','CloseTrace')
        msvcrt=@('memcmp','memset','sprintf_s')
    }
    $source = 'etl-proof.c'
    $flags = @()
    if ($Mode -eq 'R16ClockReader') {
        $source = '../hfi1r16/tdr-clock.c'
        $exports['tdh'] = @('TdhGetProperty','TdhGetPropertySize')
    }
    if ($Mode -eq 'R17PacketReader') {
        $source = '../hfi1r17/dma-events.c'
        $exports['tdh'] = @('TdhGetEventInformation','TdhGetProperty','TdhGetPropertySize')
    }
    if ($Mode -eq 'TestReader') { $flags += '-DR15_TEST_PROVIDER' }
    if ($Mode -eq 'TestWriter') {
        $source = 'test-open-etl.c'
        $exports.kernel32 += @('GetFileAttributesW','lstrcpyW','Sleep')
        $exports.advapi32 += @('EventRegister','EventUnregister','EventWrite','StartTraceW','EnableTraceEx2','ControlTraceW')
    }
    $libs = foreach ($dll in ($exports.Keys | Sort-Object)) {
        @("LIBRARY $dll.dll",'EXPORTS') + $exports[$dll] | Set-Content "$tmp/$dll.def" -Encoding Ascii
        & llvm-dlltool -m $machine -d "$tmp/$dll.def" -l "$tmp/$dll.lib"
        if ($LASTEXITCODE) { throw "llvm-dlltool failed for $dll" }
        "$tmp/$dll.lib"
    }
    & clang "--target=$target" -std=c17 -O2 -fms-extensions -fno-stack-protector -Wall -Wextra -Werror -D_NO_CRT_STDIO_INLINE @flags -isystem "$sdk/um" -isystem "$sdk/shared" -isystem "$sdk/ucrt" -isystem "$vc/include" -c "$PSScriptRoot/$source" -o "$tmp/proof.obj"
    if ($LASTEXITCODE) { throw 'Clang failed' }
    & lld-link "/machine:$Arch" /subsystem:console /entry:entry /nodefaultlib /Brepro "/out:$OutFile" "$tmp/proof.obj" @libs
    if ($LASTEXITCODE) { throw 'Link failed' }
    Get-FileHash -LiteralPath $OutFile
} finally {
    Get-ChildItem $tmp -File | Remove-Item
    Remove-Item -LiteralPath $tmp
}
