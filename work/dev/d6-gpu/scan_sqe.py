#!/usr/bin/env python3
"""D6: xref на встроенный SQE (RVA 0x19e580), длина слота, путь чтения."""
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
            return va + foff - ra
    return None

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(rva, cnt, prefix=''):
    o = off(rva)
    out = []
    for x in md.disasm(D[o:o + cnt * 4], rva):
        w = struct.unpack_from('<I', x.bytes)[0]
        out.append('%s%#x: %08x  %s %s' % (prefix, x.address, w, x.mnemonic, x.op_str))
    return out

# --- 1. все adrp на страницу 0x19e000 + следующая mem-op/add с imm ---
print('=== adrp 0x19e000 + add/ldr/str со смещением 0x580 (и близко) ===')
text = [(n, vs, va, rs, ra) for n, vs, va, rs, ra in SECS if n == '.text'][0]
name, vs, va, rs, ra = text
hits = []
for i in range(0, rs - 24, 4):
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
    for j in range(1, 8):
        w2 = struct.unpack_from('<I', D, ra + i + 4 * j)[0]
        # add imm: 100100010 sh imm12 Rn Rd
        if (w2 & 0xFF800000) == 0x91000000 and (w2 & 0x1F) == rd and ((w2 >> 5) & 0x1F) == rd:
            imm12 = (w2 >> 10) & 0xFFF
            addend = imm12 << ((w2 >> 22) & 1) * 12
            if 0x500 <= addend <= 0x700:
                hits.append((pc, rd, addend, 'add', j))
        # ldr/str unsigned imm12 (64bit: size=11, 33-34 opc) 111110 00 01 imm12 Rn Rt
        if (w2 & 0xFFC00000) in (0xF9400000, 0xF9000000, 0xB9400000, 0xB9000000):
            rn = (w2 >> 5) & 0x1F
            rt = w2 & 0x1F
            imm12 = (w2 >> 10) & 0xFFF
            scale = 4 if (w2 & 0xFFC00000) in (0xB9400000, 0xB9000000) else 8
            addend = imm12 * scale
            if rn == rd and 0x500 <= addend <= 0x700:
                hits.append((pc, rd, addend, 'ldr/str rt=%d' % rt, j))
for pc, rd, addend, kind, j in hits:
    print('  %#x: adrp x%d, 0x19e000 ; +%#x (%s, +%d insn) -> VA %#x' % (pc, rd, addend, kind, j, 0x19e580 if addend == 0x580 else 0x19e000 + addend))

# --- 2. поиск абсолютных 0x19e580 / 0x19e584 в .text/.rdata ---
print()
print('=== абсолютные вхождения VA 0x19e580..0x19e590 в образе ===')
for pat in (0x19e580, 0x19e584, 0x19e588, 0x19e57c):
    b = struct.pack('<I', pat)
    start = 0
    while True:
        k = D.find(b, start)
        if k < 0:
            break
        r = rva_of(k)
        print('  VA %#x -> файл %#x, RVA %s' % (pat, k, hex(r) if r else '(заголовок/хвост)'))
        start = k + 1

# --- 3. длина слота: хвост от 0x19e580 до первого длинного нуля/новой структуры ---
print()
print('=== хвост слота SQE: от RVA 0x19e580 ищем конец ненулевых данных ===')
o = off(0x19e580)
# .data raw size от ra
nul = None
run = 0
for i in range(0, 0x40000):
    if D[o + i] == 0:
        run += 1
        if run >= 64:
            nul = i - 63
            break
    else:
        run = 0
print('первый нулевой блок >=64 байт начинается со смещения %#x (RVA %#x)' % (nul, 0x19e580 + nul))
print('байты перед ним [-32:]:', D[o + nul - 32:o + nul].hex())
# шапка хвоста после нулей
j = o + nul
while j < len(D) and D[j] == 0:
    j += 1
print('после нулей следующий ненулевой байт: файл %#x (RVA %s), 16 байт: %s' % (j, hex(rva_of(j) or 0), D[j:j + 16].hex()))

# --- 4. контрольные сайты GMU w23 ---
print()
print('=== сайты длины GMU (w23) ===')
for rva, cnt in ((0x2bbc24, 6), (0x2b4e14, 6), (0x2bc090, 4)):
    print('--- %#x ---' % rva)
    for l in disasm(rva, cnt):
        print(' ', l)
