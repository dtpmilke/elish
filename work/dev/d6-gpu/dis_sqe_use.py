#!/usr/bin/env python3
"""D6: потребители SQE-указателя/длины: 0x2b4140..0x2b4260, 0x2b61b0..0x2b6260, 0x2b4de0..0x2b4e60."""
import struct, sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

D = open('qcdxkm8250.v2m-cm3reset.unsigned.sys', 'rb').read()
pe = struct.unpack_from('<I', D, 0x3c)[0]
ns = struct.unpack_from('<H', D, pe + 6)[0]
so = struct.unpack_from('<H', D, pe + 20)[0]
SECS = []
for k in range(ns):
    name, vs, va, rs, ra = struct.unpack_from('<8sIIII', D, pe + 24 + so + 40 * k)
    SECS.append((name.rstrip(b'\0').decode(), vs, va, rs, ra))

def off(rva):
    for name, vs, va, rs, ra in SECS:
        if va <= rva < va + min(vs, rs):
            return ra + rva - va
    sys.exit('RVA %#x вне файла' % rva)

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(rva, cnt):
    o = off(rva)
    lines = []
    for x in md.disasm(D[o:o + cnt * 4], rva):
        w = struct.unpack_from('<I', x.bytes)[0]
        lines.append((x.address, w, x.mnemonic, x.op_str))
    return lines

for start, cnt, title in (
    (0x2b4140, 72, 'копия SQE @0x2b4140'),
    (0x2b61b0, 48, 'второй потребитель @0x2b61b0'),
    (0x2b4de0, 40, 'старт GMU / w23 @0x2b4de0'),
    (0x2b5f00, 40, '0x2b5f3c потребитель'),
):
    print('=== %s ===' % title)
    for a, w, m, o in disasm(start, cnt):
        print('  %#x: %08x  %s %s' % (a, w, m, o))
    print()
