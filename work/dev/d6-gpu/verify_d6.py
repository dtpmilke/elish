#!/usr/bin/env python3
"""D6: сверка байт v2m-cm3reset.unsigned + разведка слота SQE (RVA ~0x19e580).
Только чтение. Файлы: qcdxkm8250.v2m-cm3reset.unsigned.sys, a650_gmu.bin, a650_sqe.fw в своём каталоге."""
import hashlib, struct, sys

D = open('qcdxkm8250.v2m-cm3reset.unsigned.sys', 'rb').read()
GMU = open('a650_gmu.bin', 'rb').read()
SQE = open('a650_sqe.fw', 'rb').read()

pe = struct.unpack_from('<I', D, 0x3c)[0]
ns = struct.unpack_from('<H', D, pe + 6)[0]
so = struct.unpack_from('<H', D, pe + 20)[0]
print('PE %#x, sections %d, opt %#x' % (pe, ns, so))
SECS = []
for k in range(ns):
    rec = struct.unpack_from('<8sIIII', D, pe + 24 + so + 40 * k)
    name = rec[0].rstrip(b'\0').decode()
    SECS.append((name, rec[1], rec[2], rec[3], rec[4]))  # name, vs, va, rs, ra
    print('  %-10s vs=%#x va=%#x rs=%#x ra=%#x' % (name, rec[1], rec[2], rec[3], rec[4]))

def off(rva):
    for name, vs, va, rs, ra in SECS:
        if va <= rva < va + min(vs, rs):
            return ra + rva - va
    sys.exit('RVA %#x вне файловых секций' % rva)

def dw(rva):
    return struct.unpack_from('<I', D, off(rva))[0]

print()
print('=== сверка известных мест (ожидания из патчеров/пакетов) ===')
checks = [
    (0x2aee94, 0xf2800e28, 'movk x8,#0x71 (v2, уже)'),
    (0x2aee98, 0xf2a00008, 'movk x8,#0,lsl#16 (v2, уже)'),
    (0x2bbc24, 0x52851277, 'mov w23,#0x2893 (длина GMU a650 = 41548/4)'),
    (0x2bc938, 0x5280400c, 'mov w12,#0x200 (chipid650, уже)'),
    (0x2bc940, 0x72a0c0ac, 'movk w12,#0x605,lsl#16 (chipid650, уже)'),
    (0x2bc6b8, 0xb9000137, 'str w23,[x9] (cm3reset, v2m)'),
    (0x2b850c, 0x14000010, 'b 0x2b854c (icbskip ЕЩЁ НЕТ в v2m)'),
    (0x2b5548, 0x0a5d1053, 'orr w19,w8,w13,lsr#4 (v2n-chipid ЕЩЁ НЕТ)'),
]
for rva, exp, why in checks:
    cur = dw(rva)
    mark = 'OK ' if cur == exp else '!! '
    print('%sRVA %#x: %08x (ожидали %08x)  %s' % (mark, rva, cur, exp, why))

print()
print('=== GMU-слот 0x71 @RVA 0x171790 ===')
o = off(0x171790)
slot_dw = 0x32ed
img_len = len(GMU)
same = D[o:o + img_len] == GMU
print('слот: файл %#x, %d dword (%d байт)' % (o, slot_dw, slot_dw * 4))
print('a650_gmu.bin %d байт (%#x), sha1 %s' % (img_len, img_len, hashlib.sha1(GMU).hexdigest()))
print('контент слота == a650_gmu.bin:', same)
tail = D[o + img_len:o + slot_dw * 4]
print('хвост слота после образа: %d байт, все нули: %s' % (len(tail), set(tail) == {0}))
print('первые 4 dword слота:', ' '.join('%08x' % struct.unpack_from('<I', D, o + 4 * i)[0] for i in range(4)))

print()
print('=== a650_sqe.fw ===')
print('размер %#x (%d), sha1 %s' % (len(SQE), len(SQE), hashlib.sha1(SQE).hexdigest()))
print('dword[0..3]:', ' '.join('%08x' % struct.unpack_from('<I', SQE, 4 * i)[0] for i in range(4)))

print()
print('=== слот встроенного SQE @RVA 0x19e580 ===')
o2 = off(0x19e580)
print('файловое смещение %#x' % o2)
print('первые 8 dword:', ' '.join('%08x' % struct.unpack_from('<I', D, o2 + 4 * i)[0] for i in range(8)))
print('байты[0:32]:', D[o2:o2 + 32].hex())
# поиск конца слота: нули или не-код
# ищем xref на 0x19e580 в коде (adrp/add) — перебором по всем секциям
print()
print('=== xref на 0x19e580 / 0x19e000 (adrp+add) ===')
text = None
for name, vs, va, rs, ra in SECS:
    if name == '.text':
        text = (vs, va, rs, ra)
vs, va, rs, ra = text
base_page = 0x19e000
found = []
for i in range(0, rs - 8, 4):
    w = struct.unpack_from('<I', D, ra + i)[0]
    # ADRP Xd: immlo[30:29] 10000 immhi[23:5] Rd[4:0]
    if (w & 0x9F000000) == 0x90000000:
        rd = w & 0x1F
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7FFFF
        imm = (immhi << 2 | immlo)
        if imm & (1 << 20):
            imm -= (1 << 21)
        pc = va + i
        page = (pc & ~0xFFF) + (imm << 12)
        if page == base_page:
            found.append((pc, rd, 'adrp'))
print('adrp на страницу 0x19e000: %d' % len(found))
for pc, rd, kind in found[:20]:
    # смотрим следующие 4 инструкции на add rd, rd, #imm
    fo = off(pc)
    for j in range(1, 6):
        w2 = struct.unpack_from('<I', D, fo + 4 * j)[0]
        if (w2 & 0xFFC00000) == 0x91000000 and (w2 & 0x1F) == rd and ((w2 >> 5) & 0x1F) == rd:
            imm12 = (w2 >> 10) & 0xFFF
            sh = (w2 >> 22) & 1
            addend = imm12 << (12 if sh else 0)
            print('  %#x: adrp x%d ; +%#x -> %#x' % (pc, rd, addend, page + addend))
            break
