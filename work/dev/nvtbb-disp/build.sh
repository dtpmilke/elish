#!/bin/bash
# Сборка nvtbb.sys (ARM64 KMDF) clang-cl + lld-link из WDK/SDK nupkg, тестовая подпись osslsigncode.
set -e
cd "$(dirname "$0")"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
V=10.0.28000.0
KMDF=1.17
OUT=${OUT:-~/nvtbb-out}
mkdir -p $OUT
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
  -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
  -D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -DWINNT=1 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  -DKMDF_VERSION_MAJOR=1 -DKMDF_VERSION_MINOR=17 -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
  /I$W/Include/$V/km/crt /I$W/Include/$V/km /I$W/Include/$V/shared /I$S/Include/$V/shared \
  /I$W/Include/wdf/kmdf/$KMDF \
  $NVT_DEFS /Fo$OUT/ nvtbb.c stubs.c
# wdfdriverentry.lib собран MSVC: секции .impcall/.chks64 (LNK_INFO) lld-link не выбрасывает — чистим объекты сами
rm -rf $OUT/wde && mkdir -p $OUT/wde && (cd $OUT/wde && llvm-ar x $W/Lib/wdf/kmdf/ARM64/$KMDF/wdfdriverentry.lib)
for o in $OUT/wde/*.obj; do llvm-objcopy --remove-section=.impcall --remove-section=.chks64 "$o" "$o"; done
lld-link /DRIVER /TSAWARE:NO /SUBSYSTEM:NATIVE,10.0 /ENTRY:NvtImageEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
  /SECTION:.data,RW /MAP:$OUT/nvtbb.map /OUT:$OUT/nvtbb.unsigned.sys $OUT/nvtbb.obj $OUT/stubs.obj \
  $OUT/wde/*.obj $W/Lib/wdf/kmdf/ARM64/$KMDF/wdfldr.lib \
  $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib
# тестовая цепочка: корень + лист, срок с 2015 года (один раз)
C=~/nvtbb-cert2
[ -f $C/leaf.key ] || python3 "$(pwd)/mkcerts.py" $C
osslsigncode sign -certs $C/chain.pem -key $C/leaf.key -h sha256 -n nvtbb \
  -in $OUT/nvtbb.unsigned.sys -out $OUT/nvtbb.sys.tmp && mv -f $OUT/nvtbb.sys.tmp $OUT/nvtbb.sys
ls -la $OUT
