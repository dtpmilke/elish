#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Анализ qcdxkm8250 s3: секции, дизассемблер участков, полный скан
потребителей [reg,#0x1130] и [reg,#0x1184] (записи/чтения).
Только чтение базового бинарника, вывод в out/dumps/.
"""
import os
import sys
import struct

import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_IMM, ARM64_OP_REG

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "out", "qcdxkm8250.s3-base.unsigned.sys")
DUMP = os.path.join(BASE, "out", "dumps")
os.makedirs(DUMP, exist_ok=True)

pe = pefile.PE(SRC, fast_load=True)


def rva2off(rva):
    return pe.get_offset_from_rva(rva)


def off2rva(off):
    return pe.get_rva_from_offset(off)


print("=== SECTIONS ===")
secs = []
for s in pe.sections:
    name = s.Name.rstrip(b"\x00").decode("latin1")
    va, vsz, raw, rsz = s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData
    ch = s.Characteristics
    exe = bool(ch & 0x20000000)
    secs.append((name, va, vsz, raw, rsz, exe))
    print(f"{name:8} RVA={va:#010x} VSz={vsz:#x} raw={raw:#x} rawsz={rsz:#x} exec={int(exe)}")

md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

IMAGE_BASE = pe.OPTIONAL_HEADER.ImageBase
print(f"ImageBase={IMAGE_BASE:#x} SizeOfImage={pe.OPTIONAL_HEADER.SizeOfImage:#x}")


def disasm_range(rva_start, rva_end, title, outfile):
    """Дизассемблер диапазона RVA [start,end)."""
    lines = [f"### {title}  RVA {rva_start:#x}..{rva_end:#x}"]
    off = rva2off(rva_start)
    size = rva_end - rva_start
    data = pe.__data__[off:off + size]
    for ins in md.disasm(data, rva_start):
        b = " ".join(f"{x:02x}" for x in ins.bytes)
        lines.append(f"{ins.address:08x}: {b:24} {ins.mnemonic} {ins.op_str}")
    with open(os.path.join(DUMP, outfile), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[dump] {outfile}: {len(lines)-1} insns")
    return lines


# --- Ключевые участки -------------------------------------------------
disasm_range(0x2b5520, 0x2b5600, "detect fn 0x2b5520 (модель GPU+8 -> core-id)", "detect_2b5520.txt")
disasm_range(0x2b4e00, 0x2b4f40, "GMU-wrapper: вызов детекта 0x2b4e84, условие [ctx+0x1184]", "wrap_2b4e00.txt")
disasm_range(0x2b55d8, 0x2b5760, "селектор 0x2b55d8 (family 0x4f/0x57/0x67/0x71) + вызов 0x2b5738", "selector_2b55d8.txt")
disasm_range(0x2b5c80, 0x2b5d40, "около 0x2b5cc4 (порядок вызовов)", "order_2b5c80.txt")
disasm_range(0x2b5200, 0x2b5340, "вызовы reglist 0x2b5248 / 0x2b52e8", "reglist_calls_2b5200.txt")
disasm_range(0x2b8760, 0x2b8960, "reglist-функции 0x2b8760 и 0x2b8830", "reglist_2b8760.txt")
disasm_range(0x2aedf0, 0x2aee90, "вторая запись -1 @0x2aee44", "minus1_2aee44.txt")

# --- Полный скан потребителей [reg,#0x1130] и [reg,#0x1184] -----------
TARGETS = (0x1130, 0x1184)
hits = {0x1130: [], 0x1184: []}
imm_hits = {0x1130: [], 0x1184: []}  # константы в imm-операндах (movz/add и пр.)

for name, va, vsz, raw, rsz, exe in secs:
    if not exe:
        continue
    # читаем всю сырую секцию, дизассемблируем от VA
    off = raw
    data = pe.__data__[off:off + rsz]
    for ins in md.disasm(data, va):
        for op in ins.operands:
            if op.type == ARM64_OP_MEM and op.mem.disp in TARGETS:
                d = op.mem.disp
                base = ins.reg_name(op.mem.base) if op.mem.base else "?"
                idx = ins.reg_name(op.mem.index) if op.mem.index else ""
                rw = "W" if ins.mnemonic.startswith(("str", "stl", "stx", "stp")) else "R"
                if ins.mnemonic.startswith("st"):
                    rw = "W"
                elif ins.mnemonic.startswith("ld"):
                    rw = "R"
                else:
                    rw = "?"
                hits[d].append((name, ins.address, rw, f"{ins.mnemonic} {ins.op_str}", base, idx))
            if op.type == ARM64_OP_IMM and op.imm in TARGETS:
                imm_hits[op.imm].append((name, ins.address, f"{ins.mnemonic} {ins.op_str}"))
            # add/sub с imm = 0x1000/0x130/0x184 (составные адреса от ctx)
            if op.type == ARM64_OP_IMM and op.imm in (0x1000, 0x130, 0x184, 0x1130, 0x1184):
                pass  # покрыто выше для точных; 0x1000/0x130 добавим отдельно ниже

# отдельный проход: add xN, xM, #0x1000 и последующие ldr/str [xN, #0x130/#0x184]
add_hits = []
for name, va, vsz, raw, rsz, exe in secs:
    if not exe:
        continue
    data = pe.__data__[raw:raw + rsz]
    insns = list(md.disasm(data, va))
    by_addr = {i.address: i for i in insns}
    for i, ins in enumerate(insns):
        if ins.mnemonic in ("add", "sub") and ins.operands and ins.operands[-1].type == ARM64_OP_IMM:
            imm = ins.operands[-1].imm
            if imm in (0x1000, 0x1130, 0x1184):
                # смотрим вперёд 4 инструкции на ldr/str с disp 0x130/0x184/цель
                for j in range(i + 1, min(i + 5, len(insns))):
                    n = insns[j]
                    for op in n.operands:
                        if op.type == ARM64_OP_MEM and op.mem.disp in (0x130, 0x184, 0x1130, 0x1184, 0):
                            add_hits.append((name, ins.address, f"{ins.mnemonic} {ins.op_str}",
                                             n.address, f"{n.mnemonic} {n.op_str}", op.mem.disp))

with open(os.path.join(DUMP, "consumers_1130_1184.txt"), "w", encoding="utf-8") as f:
    f.write("=== Потребители [reg,#0x1130] (масштабированные ldr/str/ldur/stur) ===\n")
    for name, addr, rw, txt, base, idx in hits[0x1130]:
        f.write(f"{name:8} {addr:08x} [{rw}] base={base:4} {txt}\n")
    f.write(f"\nВсего 0x1130: {len(hits[0x1130])}\n")
    f.write("\n=== Потребители [reg,#0x1184] ===\n")
    for name, addr, rw, txt, base, idx in hits[0x1184]:
        f.write(f"{name:8} {addr:08x} [{rw}] base={base:4} {txt}\n")
    f.write(f"\nВсего 0x1184: {len(hits[0x1184])}\n")
    f.write("\n=== IMM-константы 0x1130/0x1184 в операндах ===\n")
    for d in TARGETS:
        for name, addr, txt in imm_hits[d]:
            f.write(f"imm {d:#x}: {name:8} {addr:08x} {txt}\n")
    f.write(f"\nimm 0x1130: {len(imm_hits[0x1130])}, imm 0x1184: {len(imm_hits[0x1184])}\n")
    f.write("\n=== Составные адреса (add #0x1000/#0x1130/#0x1184 + mem) ===\n")
    for name, a1, t1, a2, t2, disp in add_hits:
        f.write(f"{name:8} {a1:08x} {t1:32} -> {a2:08x} {t2:32} disp={disp:#x}\n")
    f.write(f"\nВсего составных: {len(add_hits)}\n")

print(f"[scan] 0x1130 consumers: {len(hits[0x1130])}, 0x1184: {len(hits[0x1184])}")
print(f"[scan] imm: {len(imm_hits[0x1130])}/{len(imm_hits[0x1184])}, compound: {len(add_hits)}")
print("done")
