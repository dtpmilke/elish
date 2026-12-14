#!/bin/bash
# Сборка elishsleepst.sys (ARM64, WDM, AOSS/RPMh sleep stats, только чтение).
# clang-cl + lld-link из WSL, WDK/SDK — из C:\elish-pc\data\share\winsdk
# (в WSL это /mnt/c/elish-pc/data/share/winsdk) либо из ~/winsdk, как в d4-tsens.
# Без подписи: подпись делает координатор. OUT по умолчанию ./out.
set -euo pipefail
cd "$(dirname "$0")"

WROOT=${WROOT:-$HOME/winsdk}
if [ ! -d "$WROOT/microsoft.windows.wdk.arm64.10.0.28000.2526/c" ]; then
  if [ -d "/mnt/c/elish-pc/data/share/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c" ]; then
    WROOT=/mnt/c/elish-pc/data/share/winsdk
  fi
fi
WDK=${WDK:-$WROOT/microsoft.windows.wdk.arm64.10.0.28000.2526/c}
SDK=${SDK:-$WROOT/microsoft.windows.sdk.cpp.10.0.28000.2957/c}
V=${V:-10.0.28000.0}
OUT=${OUT:-out}

for d in "$WDK/Include/$V/km" "$SDK/Include/$V/shared"; do
  if [ ! -d "$d" ]; then
    echo "ERROR: not found: $d" >&2
    echo "       set WDK/SDK/WROOT to the extracted WDK/SDK (see REPORT.md)" >&2
    exit 1
  fi
done
command -v clang >/dev/null || { echo "ERROR: clang not in PATH" >&2; exit 1; }
command -v lld-link >/dev/null || { echo "ERROR: lld-link not in PATH" >&2; exit 1; }

mkdir -p "$OUT"
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
  -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
  -D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
  "/I$WDK/Include/$V/km/crt" "/I$WDK/Include/$V/km" "/I$WDK/Include/$V/shared" \
  "/I$SDK/Include/$V/shared" \
  "/Fo$OUT/" elishsleepst.c

lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry /MACHINE:ARM64 \
  /NODEFAULTLIB /RELEASE /OPT:REF \
  "/MAP:$OUT/elishsleepst.map" "/OUT:$OUT/elishsleepst.unsigned.sys" \
  "$OUT/elishsleepst.obj" \
  "$WDK/Lib/$V/km/ARM64/ntoskrnl.lib" "$WDK/Lib/$V/km/ARM64/hal.lib"

ls -la "$OUT/elishsleepst.unsigned.sys"
