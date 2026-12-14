param([string]$SdkInclude = "$PSScriptRoot/../../../dev/elishpcie-gpio20/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c/Include/10.0.28000.0", [string]$VcInclude, [ValidateSet("arm64","x64")][string]$Arch="arm64", [string]$OutFile, [switch]$PrivateEtwTest)


$ErrorActionPreference = 'Stop'
if (!$VcInclude) {
    $vc = Get-ChildItem "${env:ProgramFiles(x86)}/Microsoft Visual Studio/2019/BuildTools/VC/Tools/MSVC" -Directory |
        Sort-Object Name -Descending | Select-Object -First 1
    $VcInclude = Join-Path $vc.FullName 'include'
}
$SdkInclude = (Resolve-Path -LiteralPath $SdkInclude).Path
$VcInclude = (Resolve-Path -LiteralPath $VcInclude).Path
$out = if ($OutFile) { $OutFile } else { Join-Path $PSScriptRoot "frame-series-$Arch.exe" }
$target = 'aarch64-pc-windows-msvc'
$machine = 'ARM64'
$libMachine = 'arm64'
$buildDir = Join-Path ([IO.Path]::GetTempPath()) ("elish-d3d11-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $buildDir | Out-Null
try {
    $dllExports = [ordered]@{
        'kernel32' = @('CompareStringOrdinal', 'ExitProcess', 'GetStdHandle', 'GetTickCount64',
                       'lstrlenA', 'lstrlenW', 'Sleep', 'WideCharToMultiByte', 'WriteFile',
                       'GetFileType', 'FlushFileBuffers')
        'advapi32' = @('EventRegister','EventProviderEnabled','EventWriteString','EventUnregister')
        'msvcrt' = @('memcpy','memset')
        'dxgi' = @('CreateDXGIFactory1')
        'd3d11' = @('D3D11CreateDevice')

    }

    $dllExports['kernel32'] += @('GetModuleHandleW', 'GetLastError', 'ProcessIdToSessionId', 'GetCurrentProcessId', 'QueryPerformanceCounter', 'QueryPerformanceFrequency', 'CreateThread', 'CloseHandle')
    $dllExports['user32'] = @('RegisterClassW', 'CreateWindowExW', 'DefWindowProcW', 'DestroyWindow',
                                'ShowWindow', 'PeekMessageW', 'DispatchMessageW')
    if ($Arch -eq 'x64') {
        $target = 'x86_64-pc-windows-msvc'
        $machine = 'X64'
        $libMachine = 'i386:x86-64'
    }
    $dllExports['kernel32'] += @('GetCommandLineW','LocalFree','CreateFileW','MoveFileExW',
        'InitializeCriticalSection','EnterCriticalSection','LeaveCriticalSection','GetCurrentThreadId',
        'CreateProcessW','GetSystemDirectoryW','OpenProcess','QueryFullProcessImageNameW','WaitForSingleObject','GetExitCodeThread')
    $source = 'frame-series.c'
    if ($PrivateEtwTest) {
        if ($Arch -ne 'x64' -or !$OutFile) {throw 'Private ETW self-test requires x64 and explicit OutFile'}
        $source = 'test-etw.c'
        $dllExports['kernel32'] += 'GetCurrentDirectoryW'
        $dllExports['advapi32'] += @('StartTraceW','ControlTraceW','EnableTraceEx2','OpenTraceW','ProcessTrace','CloseTrace')
    }
    $dllExports['shell32'] = @('CommandLineToArgvW')
    $dllExports['user32'] += @('EnumWindows','GetWindowThreadProcessId','IsWindowVisible')
    $libs = foreach ($dll in $dllExports.Keys) {
        $def = Join-Path $buildDir "$dll.def"
        $lib = Join-Path $buildDir "$dll.lib"
        @("LIBRARY $dll.dll", 'EXPORTS') + $dllExports[$dll] | Set-Content -Encoding ascii $def
        & llvm-dlltool -m $libMachine -d $def -l $lib
        if ($LASTEXITCODE) { throw "llvm-dlltool failed for $dll" }
        $lib
    }
    $obj = Join-Path $buildDir 'frame-series.obj'

    & clang "--target=$target" -std=c17 -fms-extensions -O2 -fno-stack-protector -Wall -Wextra -Werror `
        -isystem "$SdkInclude/um" -isystem "$SdkInclude/shared" -isystem "$SdkInclude/ucrt" `
        -isystem $VcInclude -c "$PSScriptRoot/$source" -o $obj
    if ($LASTEXITCODE) { throw 'clang failed' }
    & lld-link "/machine:$machine" /subsystem:console /entry:entry /nodefaultlib /Brepro "/out:$out" $obj @libs
    if ($LASTEXITCODE) { throw 'lld-link failed' }
    Get-FileHash -LiteralPath $out
} finally {
    Get-ChildItem -LiteralPath $buildDir -File | Remove-Item
    Remove-Item -LiteralPath $buildDir
}







