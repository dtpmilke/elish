#!/usr/bin/env python3
"""Финальные контрольные сканы: материализация адреса 0x1c5bf8, mov #0xbf8, add #0xf76, контекст 0x1b8f76."""
import struct

SRC = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.src.sys"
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

def off2rva(o):
    for name, va, vs, ro, rs in secs:
        if ro <= o < ro + rs:
            return va + (o - ro), name
    return None, None

print("== 1) MOVZ/MOVK, материализующие 0x09680000, 0x00968000, 0x9680000, или 0x1c5bf8, 0x5bf8 ==")
targets_val = {0x09680000, 0x00968000, 0x9680000, 0x09680000}
found = False
for name, va, vs, ro, rs in secs:
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if (w & 0xFF800000) in (0xD2800000, 0xF2800000, 0x92800000):  # MOVZ/MOVK/MOVN 64
            hw = (w >> 21) & 3
            imm16 = (w >> 5) & 0xFFFF
            shift = hw * 16
            v = imm16 << shift
            opc = (w >> 29) & 3
            if opc == 2 and v in targets_val:  # MOVZ
                rva, _ = off2rva(off)
                print(f"  rva {rva:#x} ({name}) {w:08x} movz x{w&31}, #0x{imm16:x}, lsl #{shift} => {v:#x}")
                found = True
            if opc == 3 and imm16 in (0x968, 0x5bf8, 0x1c, 0x680, 0x68) and shift in (0, 16, 32):
                rva, _ = off2rva(off)
                print(f"  rva {rva:#x} ({name}) {w:08x} movk x{w&31}, #0x{imm16:x}, lsl #{shift}")
                found = True
if not found:
    print("  не найдено")

print("\n== 2) MOVZ/MOVK цепочки, дающие адрес 0x1c5bf8 (imm16=0x5bf8 lsl0 + 0x1c lsl16) ==")
# просто ищем movz #0x5bf8 и movk #0x1c lsl#16 рядом
cands = []
for name, va, vs, ro, rs in secs:
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if (w & 0xFFE00000) == 0xD2800000 and ((w >> 5) & 0xFFFF) == 0x5BF8:
            rva, _ = off2rva(off)
            cands.append((rva, name, w, "movz #0x5bf8"))
        if (w & 0xFFE00000) == 0xF2A00000 and ((w >> 5) & 0xFFFF) == 0x1C:
            rva, _ = off2rva(off)
            cands.append((rva, name, w, "movk #0x1c lsl#16"))
for rva, name, w, t in cands:
    print(f"  rva {rva:#x} ({name}) {w:08x} {t}")
if not cands:
    print("  не найдено")

print("\n== 3) MOV xN, #0xbf8 (movz #0xbf8) — потенциальная база для reg-offset доступа ==")
found = False
for name, va, vs, ro, rs in secs:
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if (w & 0xFFE00000) == 0xD2800000 and ((w >> 5) & 0xFFFF) == 0xBF8:
            rva, _ = off2rva(off)
            print(f"  rva {rva:#x} ({name}) {w:08x} movz x{w&31}, #0xbf8")
            found = True
if not found:
    print("  не найдено")

print("\n== 4) ADD imm #0xf76 / #3958 (второй литерал 0x1b8f76) ==")
found = False
for name, va, vs, ro, rs in secs:
    for off in range(ro, ro + rs - 3, 4):
        w = struct.unpack_from('<I', data, off)[0]
        if (w & 0xFF800000) in (0x91000000, 0xD1000000):
            imm12 = (w >> 10) & 0xFFF
            sh = (w >> 22) & 1
            if imm12 == 0xF76 and sh == 0:
                rva, _ = off2rva(off)
                print(f"  rva {rva:#x} ({name}) {w:08x} add/sub x{w&31}, x{(w>>5)&31}, #0xf76")
                found = True
if not found:
    print("  не найдено")

print("\n== 5) Контекст второго литерала 0x9680000: file 0x1b6d76 / rva 0x1b8f76, ±0x30 ==")
off = 0x1B6D76
ctx = data[off - 0x30:off + 0x34]
for i in range(0, len(ctx), 16):
    a = off - 0x30 + i
    rva, name = off2rva(a)
    hexs = " ".join(f"{b:02x}" for b in ctx[i:i + 16])
    asc = "".join(chr(b) if 32 <= b < 127 else "." for b in ctx[i:i + 16])
    print(f"  {a:#x} (rva {rva:#x} {name}): {hexs}  {asc}")
