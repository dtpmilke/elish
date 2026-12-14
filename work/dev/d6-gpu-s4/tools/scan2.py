#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Паттерн-скан потребителей [reg,#0x1130] и [reg,#0x1184] по кодировкам
ARM64 (lin. развёртка секций ненадёжна из-за данных). Дополнительно:
movz/movk/add/orr имми, составные адреса (add #0x1000 + [.,#0x130]),
и aux-скан [reg,#0x1150] (побочный эффект детекта).
"""
import os
import struct

import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "out", "qcdxkm8250.s3-base.unsigned.sys")
DUMP = os.path.join(BASE, "out", "dumps")
os.makedirs(DUMP, exist_ok=True)

pe = pefile.PE(SRC, fast_load=True)
data = pe.__data__
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

EXEC = []
for s in pe.sections:
    name = s.Name.rstrip(b"\x00").decode("latin1")
    if s.Characteristics & 0x20000000:
        EXEC.append((name, s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData))

# Load/store register (unsigned immediate): bits29-27=111, bit26=V, bits25-24=01
# size(31-30) opc(23-22) imm12(21-10) Rn(9-5) Rt(4-0)
# W-форма: size=10; X-форма: size=11. imm12 = off / (4 или 8)


def decode_ls(w):
    """Возвращает (kind, size_bits, imm12, rn, rt, off) или None."""
    if (w & 0x3B000000) != 0x39000000:
        return None
    size = (w >> 30) & 3
    opc = (w >> 22) & 3
    imm12 = (w >> 10) & 0xFFF
    rn = (w >> 5) & 0x1F
    rt = w & 0x1F
    scale = 1 << size
    off = imm12 * scale
    return size, opc, imm12, rn, rt, off


def disasm_window(rva, before=0x20, after=0x20):
    start = rva - before
    if start < 0:
        start = 0
    off = pe.get_offset_from_rva(start)
    blob = data[off:off + (before + after + 4)]
    out = []
    for ins in md.disasm(blob, start):
        mark = " <==" if ins.address == rva else ""
        out.append(f"{ins.address:08x}: {ins.bytes.hex():20} {ins.mnemonic} {ins.op_str}{mark}")
    return out


TARGETS = {0x1130, 0x1184}
AUX = {0x1150}
hits = []   # (target, section, rva, size, opc, rn, rt, rw, insn_text)
aux_hits = []

for name, va, vsz, raw, rsz in EXEC:
    for off in range(raw, raw + rsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        dec = decode_ls(w)
        if not dec:
            continue
        size, opc, imm12, rn, rt, disp = dec
        rva = va + (off - raw)
        if disp in TARGETS or disp in AUX:
            mn = None
            for ins in md.disasm(struct.pack("<I", w), rva):
                mn = f"{ins.mnemonic} {ins.op_str}"
            rw = "W" if (opc & 2) == 0 else "R"  # opc: 00=str,01=ldr,10=str(post/pre?),11=ldr
            if opc in (0, 2):
                rw = "W"
            else:
                rw = "R"
            rec = (disp, name, rva, size, opc, rn, rt, rw, mn or f"word={w:08x}")
            if disp in TARGETS:
                hits.append(rec)
            else:
                aux_hits.append(rec)

# MOVZ/MOVK/MOVN (imm16) и ADD/ORR/AND imm12 == 0x1130/0x1184 (и их hi/lo)
imm_hits = []
for name, va, vsz, raw, rsz in EXEC:
    for off in range(raw, raw + rsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        rva = va + (off - raw)
        # MOVZ/MOVN: sf(31) opc(30-29)=10 100101 hw(22-21) imm16(20-5) Rd
        if (w & 0x7F800000) in (0x52800000, 0x72800000, 0xD2800000, 0xF2800000):
            imm16 = (w >> 5) & 0xFFFF
            if imm16 in (0x1130, 0x1184, 0x44C, 0x461, 0x226, 0x130, 0x184):
                mn = ""
                for ins in md.disasm(struct.pack("<I", w), rva):
                    mn = f"{ins.mnemonic} {ins.op_str}"
                imm_hits.append((name, rva, f"mov-imm {mn}"))
        # ADD/SUB imm: sf opc(30-29) 100010 sh(22) imm12(21-10) Rn Rd
        if (w & 0x1F000000) == 0x11000000:
            imm12 = (w >> 10) & 0xFFF
            sh = (w >> 22) & 1
            val = imm12 << (12 * sh)
            if val in (0x1130, 0x1184, 0x1000, 0x130, 0x184):
                mn = ""
                for ins in md.disasm(struct.pack("<I", w), rva):
                    mn = f"{ins.mnemonic} {ins.op_str}"
                imm_hits.append((name, rva, f"add/sub-imm {mn} (val={val:#x})"))
        # ORR/AND imm (mov-alias) — 12-bit logical imm (сложная маска); ловим по immr/N через capstone-проверку только при бите-паттерне
        if (w & 0x1F800000) == 0x12000000:  # AND/ORR/EOR imm (32-bit)
            mn = ""
            ok = False
            for ins in md.disasm(struct.pack("<I", w), rva):
                mn = f"{ins.mnemonic} {ins.op_str}"
                ok = ("#0x1130" in ins.op_str) or ("#0x1184" in ins.op_str) or ("#4400" in ins.op_str) or ("#4484" in ins.op_str)
            if ok:
                imm_hits.append((name, rva, f"logic-imm {mn}"))

# Составные: add xN, xM, #0x1000 (sh=1) и последующие [xN,#0x130/#0x184] в окне ±8 инструкций
compound = []
add_sites = []  # (rva, rd, rn, val)
for name, va, vsz, raw, rsz in EXEC:
    for off in range(raw, raw + rsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w & 0x1F000000) == 0x11000000:
            imm12 = (w >> 10) & 0xFFF
            sh = (w >> 22) & 1
            val = imm12 << (12 * sh)
            if val in (0x1000, 0x1130, 0x1184, 0x130, 0x184):
                rd = w & 0x1F
                rn = (w >> 5) & 0x1F
                rva = va + (off - raw)
                add_sites.append((name, rva, rd, rn, val, w))

ls_sites = []  # все ldr/str [reg,#0x130/#0x184] (могут быть второй половиной составного)
for name, va, vsz, raw, rsz in EXEC:
    for off in range(raw, raw + rsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        dec = decode_ls(w)
        if not dec:
            continue
        size, opc, imm12, rn, rt, disp = dec
        if disp in (0x130, 0x184):
            rva = va + (off - raw)
            mn = ""
            for ins in md.disasm(struct.pack("<I", w), rva):
                mn = f"{ins.mnemonic} {ins.op_str}"
            ls_sites.append((name, rva, rn, rt, disp, mn))

for a_name, a_rva, rd, rn, val, aw in add_sites:
    for l_name, l_rva, lrn, lrt, disp, mn in ls_sites:
        if lrn == rd and abs(l_rva - a_rva) <= 0x40:
            compound.append((a_name, a_rva, rd, rn, val, l_rva, disp, mn))

with open(os.path.join(DUMP, "consumers_1130_1184.txt"), "w", encoding="utf-8") as f:
    f.write("=== ПОТРЕБИТЕЛИ [reg,#0x1130] (ldr/str unsigned-imm, полный скан exec-секций) ===\n")
    for disp in (0x1130, 0x1184):
        f.write(f"\n--- disp={disp:#x} ---\n")
        sel = [h for h in hits if h[0] == disp]
        for d, name, rva, size, opc, rn, rt, rw, mn in sel:
            f.write(f"{name:8} {rva:08x} [{rw}] size={size} rn=x{rn} rt=w/x{rt}  {mn}\n")
        f.write(f"Итого: {len(sel)}\n")
    f.write("\n=== AUX: [reg,#0x1150] (побочный эффект детекта) ===\n")
    for d, name, rva, size, opc, rn, rt, rw, mn in aux_hits:
        f.write(f"{name:8} {rva:08x} [{rw}]  {mn}\n")
    f.write(f"Итого: {len(aux_hits)}\n")
    f.write("\n=== IMM-константы (movz/movk/add/logic) 0x1130/0x1184 и производные ===\n")
    for name, rva, mn in imm_hits:
        f.write(f"{name:8} {rva:08x}  {mn}\n")
    f.write(f"Итого: {len(imm_hits)}\n")
    f.write("\n=== Составные адреса (add #imm + ldr/str [rd,#lo]) ===\n")
    for a_name, a_rva, rd, rn, val, l_rva, disp, mn in compound:
        f.write(f"{a_name:8} add@{a_rva:08x} x{rd}=x{rn}+{val:#x} -> {l_rva:08x} [x{rd},#{disp:#x}]  {mn}\n")
    f.write(f"Итого: {len(compound)}\n")
    f.write("\n=== Окна дизассемблера у каждого хита 0x1130/0x1184 ===\n")
    for d, name, rva, size, opc, rn, rt, rw, mn in hits:
        f.write(f"\n--- {rva:08x} ({mn}) ---\n")
        for line in disasm_window(rva):
            f.write(line + "\n")

print(f"hits 0x1130: {len([h for h in hits if h[0]==0x1130])}, 0x1184: {len([h for h in hits if h[0]==0x1184])}")
print(f"aux 0x1150: {len(aux_hits)}, imm: {len(imm_hits)}, compound: {len(compound)}")
for h in hits:
    print(f"  {h[2]:08x} [{h[7]}] {h[8]}")
for h in aux_hits:
    print(f"  aux {h[2]:08x} [{h[7]}] {h[8]}")
