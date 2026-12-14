#!/bin/bash
# Сборка elishbat.c (chg-ctl4: Stop/Start без зависаний, SetIclSafe read-back,
# TempBad 0x3C/0x2A, G15 NOMAP, state 4, G10 exception, ChgTempTestOffset) ->
# out/elishbat-chgctl4.unsigned.sys (ARM64, WDM, battery miniclass).
# Без подписи — подпись делает координатор. Тот же набор флагов, что в build-chgctl3.sh.
set -e
set -o pipefail
cd "$(dirname "$0")"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
V=10.0.28000.0
OUT=${OUT:-../out}
mkdir -p "$OUT"
LOG="$OUT/build.log"
: > "$LOG"
trap 'rc=$?; if [ $rc -ne 0 ]; then echo "BUILD FAILED rc=$rc" | tee -a "$LOG"; tail -40 "$LOG"; fi' EXIT

run() { echo "+ $*" >>"$LOG"; "$@" >>"$LOG" 2>&1; }

run clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /kernel /GS- /O2 /Zl /W3 /Gy \
  -Wno-ignored-pragma-intrinsic -Wno-microsoft-anon-tag -Wno-pragma-pack -Wno-unknown-pragmas \
  -D_ARM64_ -D_ARM64 -DARM64 -D_WIN64 -DWINNT=1 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000010 \
  -DPOOL_NX_OPTIN=1 -D_KERNEL_MODE \
  /I$W/Include/$V/km/crt /I$W/Include/$V/km /I$W/Include/$V/shared /I$S/Include/$V/shared \
  /Fo$OUT/ elishbat.c
run lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF \
  /MAP:$OUT/elishbat-chgctl4.map /OUT:$OUT/elishbat-chgctl4.unsigned.sys $OUT/elishbat.obj \
  $W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib $W/Lib/$V/km/ARM64/battc.lib

sha1sum "$OUT/elishbat-chgctl4.unsigned.sys" > "$OUT/sha1"
sha1sum elishbat.c >> "$OUT/sha1"
cat "$LOG"
ls -la "$OUT/elishbat-chgctl4.unsigned.sys" "$OUT/elishbat-chgctl4.map" "$OUT/sha1"
