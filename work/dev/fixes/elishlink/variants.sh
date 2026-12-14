#!/bin/bash
# Варианты для выяснения, почему Windows не грузит наши образы (0xc000007b / 487).
set -e
cd "$(dirname "$0")"
W=~/winsdk/microsoft.windows.wdk.arm64.10.0.28000.2526/c
S=~/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c
SA=~/winsdk/microsoft.windows.sdk.cpp.arm64.10.0.28000.2957/c
V=10.0.28000.0
O=~/variants; rm -rf $O; mkdir -p $O
C=~/nvtbb-cert2
CC="clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /GS- /O2 /Zl /W3 -Wno-nonportable-include-path -DUNICODE -D_UNICODE -D_WIN32_WINNT=0x0A00 /I$S/Include/$V/um /I$S/Include/$V/shared /I$W/Include/$V/km/crt"
LIBS="$SA/um/arm64/kernel32.Lib $SA/um/arm64/AdvAPI32.Lib $SA/um/arm64/cfgmgr32.lib $SA/um/arm64/ntdll.lib"
sign() { osslsigncode sign -certs $C/chain.pem -key $C/leaf.key -h sha256 -n v -in $1 -out $2 >/dev/null; }
# hello: a=10.0 подписан, b=10.0 без подписи, c=6.02 без подписи, d=6.02 подписан, e=6.02 /TSAWARE:NO без подписи
for v in a b c d e; do $CC -DVAR=$v /Fo$O/hello_$v.obj elishlink/hello.c 2>/dev/null || $CC -DVAR=$v /Fo$O/hello_$v.obj hello.c; done
L="lld-link /ENTRY:Entry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE"
$L /SUBSYSTEM:CONSOLE,10.0 /OUT:$O/hello_a.u.exe $O/hello_a.obj $SA/um/arm64/kernel32.Lib && sign $O/hello_a.u.exe $O/hello_a.exe
$L /SUBSYSTEM:CONSOLE,10.0 /OUT:$O/hello_b.exe $O/hello_b.obj $SA/um/arm64/kernel32.Lib
$L /SUBSYSTEM:CONSOLE,6.02 /OUT:$O/hello_c.exe $O/hello_c.obj $SA/um/arm64/kernel32.Lib
$L /SUBSYSTEM:CONSOLE,6.02 /OUT:$O/hello_d.u.exe $O/hello_d.obj $SA/um/arm64/kernel32.Lib && sign $O/hello_d.u.exe $O/hello_d.exe
$L /SUBSYSTEM:CONSOLE,6.02 /TSAWARE:NO /OUT:$O/hello_e.exe $O/hello_e.obj $SA/um/arm64/kernel32.Lib
# elishlink: la=как было (10.0 подписан), lb=10.0 без подписи, lc=6.02 без подписи
EO=~/elishlink-out
$CC /Gs65536 /Fo$O/ elishlink.c
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /c /GS- /O2 /Zl -fno-builtin /Fo$O/ minirt.c
$L /SUBSYSTEM:CONSOLE,10.0 /OUT:$O/el_la.u.exe $O/elishlink.obj $O/minirt.obj $LIBS && sign $O/el_la.u.exe $O/el_la.exe
$L /SUBSYSTEM:CONSOLE,10.0 /OUT:$O/el_lb.exe $O/elishlink.obj $O/minirt.obj $LIBS
$L /SUBSYSTEM:CONSOLE,6.02 /OUT:$O/el_lc.exe $O/elishlink.obj $O/minirt.obj $LIBS
# драйвер: da=как было, db=/TSAWARE:NO, dc=/TSAWARE:NO + /SECTION:.data,RW + /FILEALIGN... (данные .data не пустые)
U=/Volumes/elishbuild/share/src/elishusb
DD="lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF"
KL="$W/Lib/$V/km/ARM64/ntoskrnl.lib $W/Lib/$V/km/ARM64/hal.lib"
OBJ=~/elishusb-out/elishusb.obj
$DD /OUT:$O/drv_a.u.sys $OBJ $KL && sign $O/drv_a.u.sys $O/elishusb_a.sys
$DD /TSAWARE:NO /OUT:$O/drv_b.u.sys $OBJ $KL && sign $O/drv_b.u.sys $O/elishusb_b.sys
$DD /TSAWARE:NO /MERGE:.data=.rdata /SECTION:.rdata,RW /OUT:$O/drv_c.u.sys $OBJ $KL && sign $O/drv_c.u.sys $O/elishusb_c.sys
rm -f $O/*.u.exe $O/*.u.sys $O/*.obj
for f in $O/*; do printf "%-16s " $(basename $f); llvm-readobj --file-headers --sections $f | grep -E "MajorSubsystemVersion|Characteristics \[ \(0x[0-9A-F]{3,4}\)$" | head -1 | tr -s " "; done
