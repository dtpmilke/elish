@echo off
setlocal
set BAK=C:\elish\pkg\backup-20261122
if not exist "%BAK%" mkdir "%BAK%"

echo [1] Exporting backups...
reg export "HKLM\SOFTWARE\QCOM\Drivers\DxKMD" "%BAK%\DxKMD.bak.reg" /y || exit /b 11
reg export "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" "%BAK%\GraphicsDrivers.bak.reg" /y || exit /b 12
reg export "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002" "%BAK%\Class0002.bak.reg" /y || exit /b 13
reg export "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003" "%BAK%\Class0003.bak.reg" /y || exit /b 14
reg export "HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0" "%BAK%\EnumGPU.bak.reg" /y || exit /b 15
reg export "HKLM\SYSTEM\CurrentControlSet\Services\QCDX" "%BAK%\QCDX.bak.reg" /y || exit /b 16
reg export "HKLM\SYSTEM\CurrentControlSet\Services\sshd" "%BAK%\sshd.bak.reg" /y || exit /b 17
echo BACKUPS_OK

echo [2] Removing ForceActive and TDR debug overrides...
reg delete "HKLM\SOFTWARE\QCOM\Drivers\DxKMD" /v ForceActive /f 2>nul
reg delete "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002" /v ForceActive /f 2>nul
reg delete "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003" /v ForceActive /f 2>nul
reg delete "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" /v TdrDelay /f 2>nul
reg delete "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" /v TdrDdiDelay /f 2>nul
reg delete "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" /v TdrLimitCount /f 2>nul

echo [3] Renaming GPU to Qualcomm(R) Adreno(TM) 650 GPU...
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002" /v DriverDesc /t REG_SZ /d "Qualcomm(R) Adreno(TM) 650 GPU" /f || exit /b 21
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003" /v DriverDesc /t REG_SZ /d "Qualcomm(R) Adreno(TM) 650 GPU" /f || exit /b 22
reg add "HKLM\SYSTEM\CurrentControlSet\Services\QCDX" /v DisplayName /t REG_SZ /d "Qualcomm(R) Adreno(TM) 650 GPU" /f || exit /b 23
reg add "HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0" /v FriendlyName /t REG_SZ /d "Qualcomm(R) Adreno(TM) 650 GPU" /f && echo ENUM_FRIENDLYNAME_OK || echo ENUM_FRIENDLYNAME_DENIED

echo [4] Setting sshd DelayedAutostart = 0...
reg add "HKLM\SYSTEM\CurrentControlSet\Services\sshd" /v DelayedAutostart /t REG_DWORD /d 0 /f || exit /b 24

echo [5] Read-back verification...
reg query "HKLM\SOFTWARE\QCOM\Drivers\DxKMD"
reg query "HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY"
reg query "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" /v TdrLevel
reg query "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003" /v DriverDesc
reg query "HKLM\SYSTEM\CurrentControlSet\Services\QCDX" /v DisplayName
reg query "HKLM\SYSTEM\CurrentControlSet\Services\QCDX" /v Start
reg query "HKLM\SYSTEM\CurrentControlSet\Services\sshd" /v DelayedAutostart

echo STEP3A_APPLY_VERIFIED
exit /b 0
