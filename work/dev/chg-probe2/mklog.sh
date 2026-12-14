#!/bin/bash
# Лог компиляции (только clang /c, без линковки — чтобы не перезаписывать out/elishbat-chgprobe.unsigned.sys).
# Тот же набор флагов, что в src/build.sh.
set -e
cd "$(dirname "$0")/src"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
V=10.0.28000.0
mkdir -p /tmp/chgprobe-log
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
  -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
  -D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -DWINNT=1 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
  /I$W/Include/$V/km/crt /I$W/Include/$V/km /I$W/Include/$V/shared /I$S/Include/$V/shared \
  /Fo/tmp/chgprobe-log/ elishbat.c
