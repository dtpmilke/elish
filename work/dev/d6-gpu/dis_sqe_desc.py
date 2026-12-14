#!/usr/bin/env python3
"""D6: контекст чтения 0xfe8 @0x2ace20 и функция-копия (её x21)."""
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

print('=== 0x2acdc0..0x2ace60 (заполнение/чтение 0xfe0..0xfe8) ===')
for a, w, m, o in disasm(0x2acdc0, 42):
    print('  %#x: %08x  %s %s' % (a, w, m, o))

print()
print('=== назад от копии: поиск пролога функции до 0x2b41c8 ===')
# ищем ret перед 0x2b41c8 и stp x29,x30 после него
for rva in range(0x2b3fc0, 0x2b41c8, 4):
    w = struct.unpack_from('<I', D, off(rva))[0]
    if (w & 0xFFC003FF) == 0xA98003FD or w in (0xA9BF7BFD, 0xA9BD7BFD, 0xA9BB7BFD, 0xA9B97BFD, 0xA9B77BFD, 0xA9B57BFD, 0xA9B37BFD, 0xA9B17BFD, 0xA9AF7BFD):
        print('  кандидат пролога %#x: %08x' % (rva, w))
