#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b3.py — (b) поиск вызывающих config-writer: все ldr #0x60 и вызовы через vtable."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

mod = load()
base = mod['base']
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

# 1) все ldr с #0x60 в exec-секциях + окно после
print("=== все ldr/str [x,#0x60] в .text (с окном 8 инструкций после) ===")
for s in mod['secs']:
    if s['name'] != '.text':
        continue
    code = mod['data'][s['ro']:s['ro'] + s['rs']]
    insns = list(md.disasm(code, base + s['va']))
    count = 0
    for i, ins in enumerate(insns):
        if ins.mnemonic in ('ldr', 'str') and '#0x60]' in ins.op_str:
            count += 1
            print(f"\n  @{ins.address - base:#x}: {ins.mnemonic} {ins.op_str}")
            for nx in insns[i + 1:i + 9]:
                print(f"      {nx.address - base:#x}: {nx.mnemonic} {nx.op_str}")
    print(f"\nвсего: {count}")

# 2) blr с предшествующим ldr [x,#0x40] (Source.ops) в окне 12
print("\n=== ldr [x,#0x40] (Source.ops) -> ... -> blr (окно 12) ===")
for s in mod['secs']:
    if s['name'] != '.text':
        continue
    code = mod['data'][s['ro']:s['ro'] + s['rs']]
    insns = list(md.disasm(code, base + s['va']))
    for i, ins in enumerate(insns):
        if ins.mnemonic == 'ldr' and '#0x40]' in ins.op_str:
            for nx in insns[i + 1:i + 13]:
                if nx.mnemonic == 'blr':
                    print(f"  {ins.address - base:#x}: {ins.mnemonic} {ins.op_str} -> {nx.address - base:#x}: {nx.mnemonic} {nx.op_str}")
                    break
