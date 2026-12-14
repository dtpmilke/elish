#!/bin/bash
# Сборка elishlink.exe (ARM64, без CRT: kernel32/advapi32/cfgmgr32/ntdll) clang-cl + lld-link, тестовая подпись.
set -e
cd "$(dirname "$0")"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
SA=~/winsdk/microsoft.windows.sdk.cpp.arm64.10.0.28000.2957/c
V=10.0.28000.0
OUT=${OUT:-~/elishlink-out}
mkdir -p $OUT
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /GS- /O2 /Zl /W3 /Gy /Gs65536 \
  -Wno-unknown-pragmas -Wno-microsoft-anon-tag -Wno-pragma-pack \
  -DUNICODE -D_UNICODE -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  /I$S/Include/$V/um /I$S/Include/$V/shared /I$W/Include/$V/km/crt \
  /Fo$OUT/ elishlink.c
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /GS- /O2 /Zl /W3 -fno-builtin /Fo$OUT/ minirt.c
lld-link /SUBSYSTEM:CONSOLE,6.02 /ENTRY:Entry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
  /OUT:$OUT/elishlink.unsigned.exe $OUT/elishlink.obj $OUT/minirt.obj \
  $SA/um/arm64/kernel32.Lib $SA/um/arm64/AdvAPI32.Lib $SA/um/arm64/cfgmgr32.lib $SA/um/arm64/ntdll.lib
C=~/nvtbb-cert2
osslsigncode sign -certs $C/chain.pem -key $C/leaf.key -h sha256 -n elishlink \
  -in $OUT/elishlink.unsigned.exe -out $OUT/elishlink.exe.tmp && mv -f $OUT/elishlink.exe.tmp $OUT/elishlink.exe
ls -la $OUT
