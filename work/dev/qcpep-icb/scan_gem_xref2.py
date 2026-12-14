#!/usr/bin/env python3
"""Расширенный поиск записи в поле GEM (rva 0x1c5bf8) и литералов 0x9680000."""
import struct

SRC = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.src.sys"
GEM_RVA = 0x1C5BF8
GEM_PAGE = 0x1C5000
GEM_OFF = 0xBF8
LIT2_RVA = 0x1B8F76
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
    ch = struct.unpack_from('<I', data, off+36)[0]
    secs.append((name, va, vs, ro, rs, ch))
    print(f"{name:10} VA={va:#x} VS={vs:#x} RO={ro:#x} RS={rs:#x} chars={ch:#x} exec={bool(ch&0x20000000)}")

def off2rva(o):
    for name, va, vs, ro, rs, ch in secs:
        if ro <= o < ro + rs:
            return va + (o - ro), name
    return None, None

def rva2off(rva):
    for name, va, vs, ro, rs, ch in secs:
        if va <= rva < va + max(vs, rs) and (rva - va) < rs:
            return ro + (rva - va)
    return None

print("\n== A) ADD/SUB imm #0xbf8 по всем секциям ==")
hits = 0
for name, va, vs, ro, rs, ch in secs:
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        base = w & 0xFF800000
        if base in (0x91000000, 0xD1000000, 0x51000000, 0x11000000):  # ADD/SUB 32/64 imm
            imm12 = (w >> 10) & 0xFFF
            sh = (w >> 22) & 1
            if imm12 == GEM_OFF and sh == 0:
                rva = va + off - ro
                mn = "add" if base in (0x91000000, 0x11000000) else "sub"
                sz = "x" if base in (0x91000000, 0xD1000000) else "w"
                rd, rn = w & 0x1F, (w >> 5) & 0x1F
                print(f"  rva {rva:#x} ({name}) {w:08x}  {mn} {sz}{rd}, {sz}{rn}, #0xbf8")
                hits += 1
print(f"  итого: {hits}")

print("\n== B) LDR/STR unsigned-offset, адрессация +0xbf8 ==")
hits = 0
for name, va, vs, ro, rs, ch in secs:
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        # size(2) 111 V 01 opc(2) imm12 Rn Rt ; LDR/STR imm unsigned
        if (w & 0x3B000000) == 0x39000000:
            size = (w >> 30) & 3
            imm12 = (w >> 10) & 0xFFF
            scale = size  # bytes = 1<<size
            if imm12 == (GEM_OFF >> scale) and (GEM_OFF & ((1 << scale) - 1)) == 0:
                rva = va + off - ro
                opc = (w >> 22) & 3
                v = "ldr" if opc in (1, 3) else "str"
                print(f"  rva {rva:#x} ({name}) {w:08x}  {v} (size={1<<size}) [x{(w>>5)&0x1F}, #0xbf8]")
                hits += 1
print(f"  итого: {hits}")

print("\n== C) LDR literal -> 0x1c5bf8 или 0x1b8f76 ==")
hits = 0
for name, va, vs, ro, rs, ch in secs:
    if not (ch & 0x20000000):
        continue
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if (w & 0x3B000000) == 0x18000000:  # LDR literal 32/64
            rva = va + off - ro
            imm19 = (w >> 5) & 0x7FFFF
            if imm19 & 0x40000:
                imm19 -= 0x80000
            tgt = rva + (imm19 << 2)
            if tgt in (GEM_RVA, LIT2_RVA, GEM_RVA & ~3):
                print(f"  rva {rva:#x} ({name}) {w:08x}  ldr literal -> {tgt:#x}")
                hits += 1
print(f"  итого: {hits}")

print("\n== D) ADRP по всем exec-секциям на страницы 0x1c5000 / 0x1b8000, окно 20 инструкций ==")
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for name, va, vs, ro, rs, ch in secs:
    if not (ch & 0x20000000):
        continue
    cnt_page = 0
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if (w & 0x9F000000) != 0x90000000:
            continue
        rva_pc = va + off - ro
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= (1 << 21)
        target = (rva_pc & ~0xFFF) + (imm << 12)
        if target not in (GEM_PAGE, 0x1B8000):
            continue
        cnt_page += 1
        rd = w & 0x1F
        # смотрим 20 следующих инструкций на +0xbf8/+0xf76 или str с адресом поля
        found = False
        for x in md.disasm(data[off:off + 20 * 4], rva_pc):
            if '0xbf8' in x.op_str or '0xf76' in x.op_str or '3064' in x.op_str or '3958' in x.op_str:
                found = True
        if found:
            print(f"\n  *** ADRP x{rd} -> {target:#x} at rva {rva_pc:#x} ({name}):")
            for x in md.disasm(data[off:off + 16 * 4], rva_pc):
                mark = ""
                if '0xbf8' in x.op_str or '0xf76' in x.op_str:
                    mark = "  <<< целевое поле/литерал"
                print(f"    {x.address:x}: {x.mnemonic} {x.op_str}{mark}")
    print(f"  {name}: ADRP-хитов на страницы: {cnt_page}")
