#!/usr/bin/env python3
"""Дизассемблер ARM64 PE по RVA: dis.py file.sys rva [count] — с подсказкой литералов не нужен."""
import struct, sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
d = open(sys.argv[1], 'rb').read()
rva = int(sys.argv[2], 16); cnt = int(sys.argv[3]) if len(sys.argv) > 3 else 60
pe = struct.unpack_from('<I', d, 0x3c)[0]; ns = struct.unpack_from('<H', d, pe+6)[0]; so = struct.unpack_from('<H', d, pe+20)[0]
S = [struct.unpack_from('<4I', d, pe+24+so+40*k+8) for k in range(ns)]
for vs, va, rs, ro in S:
    if va <= rva < va + rs:
        o = ro + rva - va; break
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for x in md.disasm(d[o:o+cnt*4], rva):
    print('%x: %08x  %s %s' % (x.address, struct.unpack_from('<I', x.bytes)[0], x.mnemonic, x.op_str))
