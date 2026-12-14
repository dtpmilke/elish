#!/bin/bash
# Сборка elishwav.sys (ARM64, PortCls WaveRT + KMDF 1.17 miniport, PnP ACPI\ELSH3541) — clang-cl + lld-link в lima-ВМ,
# схема та же, что elishaud/build.sh. Подпись — тестовая цепочка ~/nvtbb-cert2 внутри ВМ (ключи никуда не копируются).
# Запуск: LIMA_HOME=/Volumes/elishbuild/lima limactl shell mu bash -lc 'cd /Volumes/elishbuild/share/src/elishwav && OUT=~/elishwav-out ./build.sh'
set -e
cd "$(dirname "$0")"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
V=10.0.28000.0
K=1.17
OUT=${OUT:-~/elishwav-out}
mkdir -p $OUT
# заголовки WDK/SDK — как системные (/imsvc): их предупреждения не наши
SYSINC="/imsvc$W/Include/$V/km/crt /imsvc$W/Include/$V/km /imsvc$W/Include/$V/shared /imsvc$S/Include/$V/shared /imsvc$W/Include/wdf/kmdf/$K"
DEFS="-D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -DWINNT=1 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE -DKMDF_VERSION_MAJOR=1 -DKMDF_VERSION_MINOR=17"
CL="clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W4 /Gy \
  -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
  -Wno-nonportable-include-path -Wno-unused-parameter"
$CL $DEFS $SYSINC /Fo$OUT/ plat.c cs35l41_fw.c
$CL /TP /std:c++17 /GR- /EHs-c- $DEFS $SYSINC /Fo$OUT/ adapter.cpp minwave.cpp mintopo.cpp
# точка входа KMDF — FxDriverEntry из wdfdriverentry.lib (вызывает наш DriverEntry); __security_* — bufferoverflowfastfailk.lib
lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:FxDriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
  /MAP:$OUT/elishwav.map /OUT:$OUT/elishwav.unsigned.sys \
  $OUT/plat.obj $OUT/cs35l41_fw.obj $OUT/adapter.obj $OUT/minwave.obj $OUT/mintopo.obj \
  $W/Lib/wdf/kmdf/ARM64/$K/wdfdriverentry.lib $W/Lib/wdf/kmdf/ARM64/$K/wdfldr.lib \
  $W/Lib/$V/km/ARM64/portcls.lib $W/Lib/$V/km/ARM64/ks.lib $W/Lib/$V/km/ARM64/libcntpr.lib \
  $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib $W/Lib/$V/km/ARM64/bufferoverflowfastfailk.lib
# dev-сборка (unsigned): шаг подписи (osslsigncode, ~/nvtbb-cert2) пропущен намеренно —
# подпись делает координатор; выход = elishwav.unsigned.sys
cp -f $OUT/elishwav.unsigned.sys $OUT/elishwav.sys
cp -f $OUT/elishwav.sys ./elishwav.sys
shasum $OUT/elishwav.unsigned.sys
ls -la $OUT/elishwav.unsigned.sys
