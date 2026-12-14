#!/usr/bin/env python3
"""Поиск кода, который может записывать 0x9680000 в поле GEM (RVA 0x1c5bf8).
1) Литералы 0x09680000 (4/8 байт LE) во всём файле.
2) MOVZ/MOVK/MOVN с imm, дающим 0x09680000.
3) ADRP в .text на страницу 0x1c5000 (страница поля) + ближайшие инструкции.
"""
import struct, sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SRC = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.src.sys"
GEM_RVA = 0x1C5BF8
GEM_PAGE = GEM_RVA & ~0xFFF
VAL = 0x09680000

data = open(SRC, "rb").read()

pe = struct.unpack_from('<I', data, 0x3c)[0]
ns = struct.unpack_from('<H', data, pe+6)[0]
so = struct.unpack_from('<H', data, pe+20)[0]
secs = []
for k in range(ns):
    off = pe+24+so+40*k
    name = data[off:off+8].rstrip(b'\x00').decode('latin1')
    vs, va, rs, ro = struct.unpack_from('<4I', data, off+8)
    secs.append((name, va, vs, ro, rs))

def rva2off(rva):
    for name, va, vs, ro, rs in secs:
        if va <= rva < va + max(vs, rs):
            return ro + (rva - va), name
    return None, None

def off2rva(o):
    for name, va, vs, ro, rs in secs:
        if ro <= o < ro + rs:
            return va + (o - ro), name
    return None, None

print("== 1) Литералы 0x09680000 в файле ==")
pat4 = struct.pack('<I', VAL)
pat8 = struct.pack('<Q', VAL)
i = 0
while True:
    i = data.find(pat4, i)
    if i < 0:
        break
    rva, name = off2rva(i)
    is8 = data[i:i+8] == pat8
    print(f"  off {i:#x} rva {rva:#x} ({name}) {'8byte' if is8 else '4byte'}")
    i += 4

print("\n== 2) MOV-инструкции, материализующие 0x09680000 в .text ==")
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
text = [(n, va, vs, ro, rs) for n, va, vs, ro, rs in secs if n == '.text'][0]
_, tva, tvs, tro, trs = text
found_mov = []
for off in range(tro, tro + trs - 3, 4):
    w = struct.unpack_from('<I', data, off)[0]
    # MOVZ 64: 1 10 100101 hw imm16 rd ; MOVN 64: 1 00 100101 ... ; MOVK 64: 1 11 100101 ...
    if (w & 0xFF800000) in (0xD2800000, 0x92800000, 0xF2800000):
        opc = (w >> 29) & 3
        hw = (w >> 21) & 3
        imm16 = (w >> 5) & 0xFFFF
        rd = w & 0x1F
        shift = hw * 16
        if opc == 2:  # MOVZ
            v = imm16 << shift
            if v == VAL:
                found_mov.append((off, tva + off - tro, f"movz x{rd}, #0x{imm16:x}, lsl #{shift}", w))
        elif opc == 0:  # MOVN
            v = (~(imm16 << shift)) & 0xFFFFFFFFFFFFFFFF
            if v == VAL:
                found_mov.append((off, tva + off - tro, f"movn x{rd}, #0x{imm16:x}, lsl #{shift}", w))
        elif opc == 3:  # MOVK — часть значения; интересно совпадение imm16=0x968 при lsl16
            if shift == 16 and imm16 == 0x968:
                found_mov.append((off, tva + off - tro, f"movk x{rd}, #0x968, lsl #16", w))
            if shift == 16 and imm16 == 0x680:
                found_mov.append((off, tva + off - tro, f"movk x{rd}, #0x680, lsl #16?", w))
for off, rva, mn, w in found_mov:
    print(f"  rva {rva:#x} (file {off:#x}): {w:08x}  {mn}")
if not found_mov:
    print("  не найдено")

print("\n== 3) ADRP в .text на страницу 0x1c5000 ==")
adrp_hits = []
for off in range(tro, tro + trs - 3, 4):
    w = struct.unpack_from('<I', data, off)[0]
    if (w & 0x9F000000) == 0x90000000:  # ADRP
        rva_pc = tva + off - tro
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= (1 << 21)
        target = (rva_pc & ~0xFFF) + (imm << 12)
        if target == GEM_PAGE:
            rd = w & 0x1F
            adrp_hits.append((off, rva_pc, rd, w))

print(f"  всего ADRP-хитов на страницу поля: {len(adrp_hits)}")
for off, rva_pc, rd, w in adrp_hits:
    print(f"\n  --- ADRP x{rd} -> page {GEM_PAGE:#x} at rva {rva_pc:#x} ---")
    chunk = data[off:off + 4*12]
    for x in md.disasm(chunk, rva_pc):
        mark = ""
        if '0xbf8' in x.op_str or '#3064' in x.op_str:
            mark = "  <<< +0xbf8 = GEM field"
        if 'str' in x.mnemonic or 'stur' in x.mnemonic or 'stp' in x.mnemonic:
            mark += "  [STORE]"
        print(f"    {x.address:x}: {x.mnemonic} {x.op_str}{mark}")
