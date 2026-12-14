#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Дополнение: reglist 0x2b8830, окна потребителей, imm-формы 0x1130/0x1184/0x1150,
регистровая адресация (add xN,xM,xK / mov xK,#imm)."""
import os
import struct

import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "out", "qcdxkm8250.s3-base.unsigned.sys")
DUMP = os.path.join(BASE, "out", "dumps")

pe = pefile.PE(SRC, fast_load=True)
data = pe.__data__
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)


def disasm_range(rva_start, rva_end):
    off = pe.get_offset_from_rva(rva_start)
    blob = data[off:off + (rva_end - rva_start)]
    return [f"{i.address:08x}: {i.bytes.hex():20} {i.mnemonic} {i.op_str}"
            for i in md.disasm(blob, rva_start)]


def disasm_window(rva, before=0x28, after=0x30):
    start = rva - before
    off = pe.get_offset_from_rva(start)
    blob = data[off:off + (before + after + 4)]
    out = []
    for ins in md.disasm(blob, start):
        mark = "  <<<" if ins.address == rva else ""
        out.append(f"{ins.address:08x}: {ins.bytes.hex():20} {ins.mnemonic} {ins.op_str}{mark}")
    return out


lines = []
lines.append("### reglist-функция 0x2b8830 (вызов 0x2b5248) — отдельно, после литералов")
lines += disasm_range(0x2b8830, 0x2b8960)

lines.append("\n### Окна всех потребителей [ctx+0x1130] / [ctx+0x1184]")
for rva, note in [
    (0x1ea64, "R 0x1130"),
    (0x1efd4, "R 0x1130"),
    (0x2aee44, "W 0x1130 (init -1)"),
    (0x2b4348, "R 0x1130"),
    (0x2b4d80, "R 0x1130"),
    (0x2b4e78, "R 0x1184 (gate detect)"),
    (0x2b4e88, "W 0x1184 (clear)"),
    (0x2b4f28, "R 0x1130"),
    (0x2b52b0, "R 0x1130"),
    (0x2b55b4, "W 0x1130 (detect)"),
    (0x2b55f8, "R 0x1130 (selector entry)"),
    (0x2b5678, "W 0x1184 (sel 0x71)"),
    (0x2b5684, "W 0x1130 (sel 0x71)"),
    (0x2b5698, "W 0x1184 (sel 0x67)"),
    (0x2b56a4, "W 0x1130 (sel 0x67)"),
    (0x2b56b8, "W 0x1184 (sel 0x57)"),
    (0x2b56c4, "W 0x1130 (sel 0x57)"),
    (0x2b56d8, "mov x12,#0x1184 (sel 0x4f)"),
    (0x2b56dc, "W 0x1184 (sel 0x4f)"),
    (0x2b5720, "R 0x1184 регр.форма (sel 0x4f tail)"),
    (0x2b572c, "W 0x1130 (sel 0x4f)"),
    (0x2b5cc8, "R 0x1130 (после селектора)"),
    (0x2b876c, "R 0x1130 (reglist 0x2b8760)"),
    (0x2b883c, "R 0x1130 (reglist 0x2b8830)"),
    (0x2b8910, "R 0x1130"),
    (0x2bafdc, "R 0x1130"),
    (0x2b554c, "W 0x1150 (detect, aux)"),
]:
    lines.append(f"\n--- {rva:08x} [{note}] ---")
    lines += disasm_window(rva)

# imm-скан: movz/movk/add/orr ровно 0x1130/0x1184/0x1150
lines.append("\n### IMM-формы 0x1130/0x1184/0x1150 (movz/movk/add/logic)")
EXEC = [(s.Name.rstrip(b"\x00").decode("latin1"), s.VirtualAddress, s.SizeOfRawData, s.PointerToRawData)
        for s in pe.sections if s.Characteristics & 0x20000000]
for name, va, rsz, raw in EXEC:
    for off in range(raw, raw + rsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        rva = va + (off - raw)
        mn = None
        blob = struct.pack("<I", w)
        for ins in md.disasm(blob, rva):
            mn = f"{ins.mnemonic} {ins.op_str}"
        if mn is None:
            continue
        for tgt in ("#0x1130", "#0x1184", "#0x1150", "#4400", "#4484", "#4432"):
            if tgt in mn:
                lines.append(f"{name:8} {rva:08x}  {mn}")
                break

with open(os.path.join(DUMP, "extra_scan.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print(f"extra_scan.txt: {len(lines)} lines")
