@echo off
rem Helper for INSTALL.md. Runs as SYSTEM via Task Scheduler (only SYSTEM may
rem write to the Enum branch). Argument: install | uninstall.
rem It intentionally does NOT write Guard: installing or reinstalling must not
rem clear a guard left by a crashed run.  Guard is an operator decision.
setlocal enabledelayedexpansion
set "SYS={4D36E97D-E325-11CE-BFC1-08002BE10318}"
set "CLS=HKLM\SYSTEM\CurrentControlSet\Control\Class\%SYS%"
set "ENUM=HKLM\SYSTEM\CurrentControlSet\Enum\ROOT\ELISHGPU\0000"
set "DONE=%SystemRoot%\Temp\elishgpu_system.done"
set "DESC=elish GPU MMIO observer (read-only, gated)"

set "DRV="
for /f "tokens=2,*" %%a in ('reg query "%ENUM%" /v Driver 2^>nul ^| find "Driver"') do set "DRV=%%b"

if /i "%~1"=="uninstall" goto uninstall
if defined DRV goto haveidx

set /a N=8999
:nextidx
set /a N+=1
if %N% gtr 9099 (
    > "%DONE%" echo     ERROR: no free System class instance number
    exit /b 1
)
set "IDX=%N%"
reg query "%CLS%\%IDX%" >nul 2>&1
if not errorlevel 1 goto nextidx
set "DRV=%SYS%\%IDX%"

:haveidx
for /f "tokens=2 delims=\" %%a in ("%DRV%") do set "IDX=%%a"
reg add "%CLS%\%IDX%" /v DriverDesc /t REG_SZ /d "%DESC%" /f >nul
reg add "%CLS%\%IDX%" /v ProviderName /t REG_SZ /d "elish" /f >nul
reg add "%CLS%\%IDX%" /v DriverVersion /t REG_SZ /d "1.0.0.0" /f >nul
reg add "%CLS%\%IDX%" /v DriverDate /t REG_SZ /d "11-06-2026" /f >nul
reg add "%CLS%\%IDX%" /v InfPath /t REG_SZ /d "elishgpu.inf" /f >nul
reg add "%CLS%\%IDX%" /v InfSection /t REG_SZ /d "elishgpu" /f >nul
reg add "%CLS%\%IDX%" /v MatchingDeviceId /t REG_SZ /d "ROOT\ELISHGPU" /f >nul

reg add "%ENUM%" /v HardwareID /t REG_MULTI_SZ /d "ROOT\ELISHGPU" /f >nul
reg add "%ENUM%" /v Service /t REG_SZ /d "elishgpu" /f >nul
reg add "%ENUM%" /v ClassGUID /t REG_SZ /d "%SYS%" /f >nul
reg add "%ENUM%" /v Class /t REG_SZ /d "System" /f >nul
reg add "%ENUM%" /v ConfigFlags /t REG_DWORD /d 0 /f >nul
reg add "%ENUM%" /v Capabilities /t REG_DWORD /d 0 /f >nul
reg add "%ENUM%" /v DeviceDesc /t REG_SZ /d "%DESC%" /f >nul
reg add "%ENUM%" /v Mfg /t REG_SZ /d "Xiaomi" /f >nul
reg add "%ENUM%" /v Driver /t REG_SZ /d "%DRV%" /f >nul
if errorlevel 1 (
    > "%DONE%" echo     ERROR: cannot write Enum\ROOT\ELISHGPU
    exit /b 1
)

> "%DONE%" echo     OK: device ROOT\ELISHGPU\0000, class instance %DRV%
exit /b 0

:uninstall
if defined DRV (
    for /f "tokens=2 delims=\" %%a in ("%DRV%") do reg delete "%CLS%\%%a" /f >nul 2>&1
)
reg delete "HKLM\SYSTEM\CurrentControlSet\Enum\ROOT\ELISHGPU" /f >nul 2>&1
> "%DONE%" echo     OK: device ROOT\ELISHGPU removed
exit /b 0
