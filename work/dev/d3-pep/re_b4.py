#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b4.py — (b) вызывающая цепочка: BL по всем секциям + разбор ops-функций Lucid/Zonda."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, disasm, fmt, rva2off
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

mod = load()
base = mod['base']
LUCID = 0x100770
ZONDA = 0x1011d0

# 1) BL/B на writer по ВСЕМ секциям
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
print("=== BL/B на FUN_140100770 / FUN_1401011d0 по всем секциям ===")
for s in mod['secs']:
    code = mod['data'][s['ro']:s['ro'] + s['rs']]
    for ins in md.disasm(code, base + s['va']):
        if ins.mnemonic in ('bl', 'b'):
            try:
                dest = int(ins.op_str, 16)
            except ValueError:
                continue
            rva = ins.address - base
            if dest == base + LUCID:
                print(f"  {ins.mnemonic} из {s['name']} RVA {rva:#x} -> Lucid writer")
            if dest == base + ZONDA:
                print(f"  {ins.mnemonic} из {s['name']} RVA {rva:#x} -> Zonda writer")

# 2) разбор функций-соседей (ops Lucid)
for name, rva, sz in (
    ("ops[4] FUN_1401004e0 (set-rate?)", 0x1004e0, 0xb0),
    ("FUN_140100228 (L/alpha writer?)", 0x100228, 0x220),
    ("ops[11] FUN_140100740", 0x100740, 0x30),
    ("ops[12] FUN_140100770 (config-writer)", 0x100770, 0xa8),
):
    print(f"\n=== {name} ===")
    for ins in disasm(mod, rva, sz):
        print(" ", fmt(ins))

# 3) разбор Zonda set-rate цепочки
for name, rva, sz in (
    ("zonda ops[4] FUN_140100f50", 0x100f50, 0xf0),
    ("zonda ops[5] FUN_140101040", 0x101040, 0x190),
):
    print(f"\n=== {name} ===")
    for ins in disasm(mod, rva, sz):
        print(" ", fmt(ins))
