#!/usr/bin/env python3
"""D6: пролог функции @0x2b55d8 (источник x22) + потребители [x19+0x11b8]/[x19+0x11b0]."""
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

print('=== пролог функции @0x2b55d8 (до 0x2b56d4) ===')
for a, w, m, o in disasm(0x2b55d8, 64):
    print('  %#x: %08x  %s %s' % (a, w, m, o))

print()
print('=== поиск ссылок на смещения 0x11b0/0x11b8 от x19 (все секции) ===')
EXEC = [s for s in SECS if s[0] in ('.text', 'PAGE', 'INIT', 'DxKmdAto')]
for name, vs, va, rs, ra in EXEC:
    for i in range(0, rs - 4, 4):
        w = struct.unpack_from('<I', D, ra + i)[0]
        # ldr/str unsigned imm 32/64: 1x111 0 0 x ... ; быстрее: перебор по imm12*scale
        if (w & 0x3B000000) == 0x39000000 or (w & 0x3B000000) == 0x39400000 or (w & 0xFFC00000) in (0xF9400000, 0xF9000000, 0xB9400000, 0xB9000000, 0x79400000, 0x79000000, 0x39400000, 0x39000000):
            rn = (w >> 5) & 0x1F
            rt = w & 0x1F
            imm12 = (w >> 10) & 0xFFF
            sz = (w >> 30) & 3
            scale = 1 << sz
            addend = imm12 * scale
            if addend in (0x11b0, 0x11b8):  # любой базовый регистр
                print('  [%s] %#x: %08x  %s rt=x%d, [x%d, #%#x]' % (name, va + i, w, 'ldr' if w & 0x00400000 else 'str', rt, rn, addend))
