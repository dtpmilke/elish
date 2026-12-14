#!/usr/bin/env python3
"""D6: функция выбора SQE-образа (вокруг 0x2b5548/0x2b55d8) + xref 0x19e580 во всех секциях."""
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
    return None, None

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(rva, cnt):
    o = off(rva)
    lines = []
    for x in md.disasm(D[o:o + cnt * 4], rva):
        w = struct.unpack_from('<I', x.bytes)[0]
        lines.append((x.address, w, x.mnemonic, x.op_str))
    return lines

print('=== 0x2b54c0..0x2b5560 (начало функции, сайт v2n-chipid 0x2b5548) ===')
for a, w, m, o in disasm(0x2b54c0, 40):
    print('  %#x: %08x  %s %s' % (a, w, m, o))

print()
print('=== литералы 0x2b55c8..0x2b55e8 ===')
for rva in range(0x2b55c8, 0x2b55e8, 4):
    print('  %#x: %08x' % (rva, struct.unpack_from('<I', D, off(rva))[0]))

print()
print('=== xref страницы 0x19e000 во всех исполняемых секциях (.text, PAGE, INIT, DxKmdAto) ===')
EXEC = [s for s in SECS if s[0] in ('.text', 'PAGE', 'INIT', 'DxKmdAto')]
hits = []
for name, vs, va, rs, ra in EXEC:
    for i in range(0, rs - 8, 4):
        w = struct.unpack_from('<I', D, ra + i)[0]
        if (w & 0x9F000000) != 0x90000000:
            continue
        rd = w & 0x1F
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7FFFF
        imm = (immhi << 2 | immlo)
        if imm & (1 << 20):
            imm -= 1 << 21
        pc = va + i
        page = (pc & ~0xFFF) + (imm << 12)
        if page != 0x19e000:
            continue
        # дальше 12 инструкций: add/ldr/str со смещением 0x580 (или близко), любые регистры
        for j in range(1, 13):
            w2 = struct.unpack_from('<I', D, ra + i + 4 * j)[0]
            rn = (w2 >> 5) & 0x1F
            # add imm (64): 1001 0001 0x
            if (w2 & 0xFF800000) == 0x91000000 and rn == rd:
                imm12 = (w2 >> 10) & 0xFFF
                addend = imm12 << (((w2 >> 22) & 1) * 12)
                if 0x500 <= addend <= 0x600:
                    hits.append((name, pc, rd, addend, 'add x%d' % (w2 & 0x1F), j))
            if (w2 & 0xFFC00000) in (0xF9400000, 0xF9000000, 0xB9400000, 0xB9000000, 0x39400000, 0x39000000):
                scale = {0xF9400000: 8, 0xF9000000: 8, 0xB9400000: 4, 0xB9000000: 4, 0x39400000: 1, 0x39000000: 1}[w2 & 0xFFC00000]
                imm12 = (w2 >> 10) & 0xFFF
                addend = imm12 * scale
                if rn == rd and 0x500 <= addend <= 0x600:
                    hits.append((name, pc, rd, addend, '%s x%d' % (m := ('ldr' if w2 & 0x00400000 else 'str'), w2 & 0x1F), j))
for h in hits:
    print('  [%s] %#x: adrp x%d, 0x19e000 ; +%#x (%s) -> %#x  (+%d)' % (h[0], h[1], h[2], h[3], h[4], 0x19e000 + h[3], h[5]))
print('всего:', len(hits))

print()
print('=== константы длин 0x26de/0x1e84/0x7b90 в коде (movz/movk/literal) ===')
for name, vs, va, rs, ra in EXEC:
    for i in range(0, rs - 4, 4):
        w = struct.unpack_from('<I', D, ra + i)[0]
        if (w & 0xFF800000) in (0x52800000, 0x72800000):  # movz/movk 32
            imm16 = (w >> 5) & 0xFFFF
            if imm16 in (0x26de, 0x1e84, 0x7b90, 0x1ee4, 0x1ee3, 0x7b8c, 0x26df, 0x1e85):
                hw = (w >> 21) & 3
                print('  [%s] %#x: %08x  imm16=%#x hw=%d' % (name, va + i, w, imm16, hw))
        if (w & 0xFFE00000) == 0x18000000:  # ldr literal 32
            pc = va + i
            imm19 = (w >> 5) & 0x7FFFF
            if imm19 & 0x40000:
                imm19 -= 0x80000
            tgt = pc + imm19 * 4
            try:
                val = struct.unpack_from('<I', D, off(tgt))[0]
            except SystemExit:
                continue
            if val in (0x26de, 0x1e84, 0x7b90, 0x1ee4, 0x1ee3, 0x7b8c):
                print('  [%s] %#x: ldr w, literal %#x = %#x' % (name, pc, tgt, val))
