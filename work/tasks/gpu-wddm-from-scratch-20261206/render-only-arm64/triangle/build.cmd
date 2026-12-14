@echo off
setlocal
set "target=%~1"
if not defined target set "target=arm64"
if /i "%target%"=="arm64" (
    set "target=arm64"
    set "vc_arch=x64_arm64"
) else if /i "%target%"=="x64" (
    set "target=x64"
    set "vc_arch=x64"
) else (
    >&2 echo Usage: build.cmd [arm64^|x64]
    exit /b 2
)
if not "%~2"=="" (
    >&2 echo Usage: build.cmd [arm64^|x64]
    exit /b 2
)

set "vswhere=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "vc_component=Microsoft.VisualStudio.Component.VC.Tools.x86.x64"
if "%target%"=="arm64" set "vc_component=Microsoft.VisualStudio.Component.VC.Tools.ARM64"
set "vs_path="
for /f "usebackq delims=" %%V in (`"%vswhere%" -latest -products * -requires %vc_component% -property installationPath`) do set "vs_path=%%V"
if not defined vs_path (
    >&2 echo Visual Studio C++ tools for %target% were not found.
    exit /b 1
)
call "%vs_path%\VC\Auxiliary\Build\vcvarsall.bat" %vc_arch%
if errorlevel 1 exit /b 1
set "fxc=%WindowsSdkVerBinPath%x64\fxc.exe"
if not exist "%fxc%" (
    >&2 echo Windows SDK x64 fxc.exe was not found at "%fxc%".
    exit /b 1
)

set "out=%~dp0out\%target%"
if not exist "%out%\" mkdir "%out%"
if not exist "%out%\" exit /b 1
pushd "%out%" || exit /b 1
call :build
set "build_status=%errorlevel%"
popd
exit /b %build_status%

:build
"%fxc%" /nologo /Ges /WX /O3 /T vs_4_0 /E VSMain /Fh vs_bytecode.h /Vn kVertexShader "%~dp0triangle.hlsl" || exit /b 1
"%fxc%" /nologo /Ges /WX /O3 /T ps_4_0 /E PSMain /Fh ps_bytecode.h /Vn kPixelShader "%~dp0triangle.hlsl" || exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /I . "%~dp0triangle.cpp" /Fe:triangle.exe /link /INCREMENTAL:NO /MACHINE:%target% d3d11.lib dxgi.lib || exit /b 1
echo Built "%out%\triangle.exe"
exit /b 0
