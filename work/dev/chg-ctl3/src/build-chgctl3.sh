#!/bin/bash
# Сборка elishbat.c (chg-ctl3: правки G1-G3, G5-G7, G9-G10, G12, G14, G15) ->
# out/elishbat-chgctl3.unsigned.sys (ARM64, WDM, battery miniclass).
# Без подписи — подпись делает координатор. Тот же набор флагов, что в src/build-chgctl.sh.
set -e
cd "$(dirname "$0")"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
V=10.0.28000.0
OUT=${OUT:-../out}
mkdir -p $OUT
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
  -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
  -D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -DWINNT=1 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
  /I$W/Include/$V/km/crt /I$W/Include/$V/km /I$W/Include/$V/shared /I$S/Include/$V/shared \
  /Fo$OUT/ elishbat.c
lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
  /MAP:$OUT/elishbat-chgctl3.map /OUT:$OUT/elishbat-chgctl3.unsigned.sys $OUT/elishbat.obj \
  $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib $W/Lib/$V/km/ARM64/battc.lib
ls -la $OUT/elishbat-chgctl3.unsigned.sys
