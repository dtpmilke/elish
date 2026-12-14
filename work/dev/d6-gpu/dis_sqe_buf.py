#!/usr/bin/env python3
"""D6: кто читает ctx+0xfe0..0x1004 (буфер SQE) и пролог копии 0x1334c8; шапка второй таблицы 0x1a84a0."""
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

def rva_of(foff):
    for name, vs, va, rs, ra in SECS:
        if ra <= foff < ra + rs:
            return name, va + foff - ra
    return '?', None

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(rva, cnt):
    o = off(rva)
    lines = []
    for x in md.disasm(D[o:o + cnt * 4], rva):
        w = struct.unpack_from('<I', x.bytes)[0]
        lines.append((x.address, w, x.mnemonic, x.op_str))
    return lines

print('=== шапка таблицы не-0x71 @0x1a84a0 ===')
o = off(0x1a84a0)
print('первые 8 dword:', ' '.join('%08x' % struct.unpack_from('<I', D, o + 4 * i)[0] for i in range(8)))

print()
print('=== пролог копии @0x1334c8 ===')
for a, w, m, o2 in disasm(0x1334c8, 24):
    print('  %#x: %08x  %s %s' % (a, w, m, o2))

print()
print('=== ссылки на ctx-смещения 0xfe0..0x1008 (ldr/str) ===')
EXEC = [s for s in SECS if s[0] in ('.text', 'PAGE', 'INIT', 'DxKmdAto')]
want = set(range(0xfe0, 0x1009, 4))
for name, vs, va, rs, ra in EXEC:
    for i in range(0, rs - 4, 4):
        w = struct.unpack_from('<I', D, ra + i)[0]
        if (w & 0xFFC00000) in (0xF9400000, 0xF9000000, 0xB9400000, 0xB9000000, 0x79400000, 0x79000000, 0x39400000, 0x39000000):
            sz = (w >> 30) & 3
            imm12 = (w >> 10) & 0xFFF
            addend = imm12 * (1 << sz)
            if addend in want:
                rn = (w >> 5) & 0x1F
                rt = w & 0x1F
                print('  [%s] %#x: %08x  %s x%d, [x%d, #%#x]' % (name, va + i, w, 'ldr' if w & 0x00400000 else 'str', rt, rn, addend))
