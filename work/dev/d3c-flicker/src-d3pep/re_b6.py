#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b6.py — (b) повторный поиск вызывающих с skipdata=True."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, find_bl_to, find_literal_refs, find_ldr_off_blr
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

mod = load()
base = mod['base']
LUCID = 0x100770
ZONDA = 0x1011d0

print("=== BL на Lucid writer (все секции) ===")
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.skipdata = True
for s in mod['secs']:
    code = mod['data'][s['ro']:s['ro'] + s['rs']]
    for ins in md.disasm(code, base + s['va']):
        if ins.mnemonic in ('bl', 'b'):
            try:
                dest = int(ins.op_str, 16)
            except ValueError:
                continue
            if dest == base + LUCID:
                print(f"  {ins.mnemonic} из {s['name']} RVA {ins.address - base:#x} -> Lucid writer")
            if dest == base + ZONDA:
                print(f"  {ins.mnemonic} из {s['name']} RVA {ins.address - base:#x} -> Zonda writer")

print("\n=== литеральные ссылки на ops-таблицы (все секции) ===")
for name, va in (("ops-lucid 0x14019f960", 0x14019f960), ("ops-zonda 0x14019f9f0", 0x14019f9f0)):
    for sec in ('.text', 'INIT', 'PAGE'):
        hits = find_literal_refs(mod, va, section=sec)
        if hits:
            print(f"  {name} [{sec}]: {len(hits)} попаданий")
            for rva, form, txt in hits[:20]:
                print(f"    {rva:#x} {form}: {txt}")

print("\n=== ldr [x,#0x60] -> blr ===")
for sec in ('.text', 'INIT', 'PAGE'):
    hits = find_ldr_off_blr(mod, 0x60, section=sec)
    if hits:
        print(f"  [{sec}]: {len(hits)}")
        for a, b, txt in hits[:30]:
            print(f"    {a:#x} -> blr@{b:#x}: {txt}")

print("\n=== ldr [x,#0x40] -> blr (Source.ops) ===")
for sec in ('.text', 'INIT', 'PAGE'):
    hits = find_ldr_off_blr(mod, 0x40, section=sec)
    if hits:
        print(f"  [{sec}]: {len(hits)}")
        for a, b, txt in hits[:30]:
            print(f"    {a:#x} -> blr@{b:#x}: {txt}")
