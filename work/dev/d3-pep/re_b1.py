#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b1.py — (b) разбор config-writer PLL: FUN_140100770 (Lucid), FUN_1401011d0 (Zonda)."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, disasm, fmt, find_bl_to, find_b_to, find_literal_refs, find_ldr_off_blr, rva2off
import struct

mod = load()
print(f"ImageBase {mod['base']:#x}, секций {len(mod['secs'])}")
for s in mod['secs']:
    print(f"  {s['name']:10s} va {s['va']:#x} vs {s['vs']:#x} ro {s['ro']:#x} rs {s['rs']:#x}")

LUCID = 0x100770   # FUN_140100770
ZONDA = 0x1011d0   # FUN_1401011d0

print("\n=== FUN_140100770 (Lucid config-writer), RVA 0x100770, 0x180 байт ===")
for ins in disasm(mod, LUCID, 0x180):
    print(" ", fmt(ins))

print("\n=== FUN_1401011d0 (Zonda config-writer), RVA 0x1011d0, 0x160 байт ===")
for ins in disasm(mod, ZONDA, 0x160):
    print(" ", fmt(ins))

print("\n=== прямые BL на Lucid writer ===")
for rva in find_bl_to(mod, LUCID):
    print(f"  вызов из RVA {rva:#x}")
print("=== прямые BL на Zonda writer ===")
for rva in find_bl_to(mod, ZONDA):
    print(f"  вызов из RVA {rva:#x}")

print("\n=== литеральные ссылки на ops-таблицы ===")
for name, va in (("ops-lucid 0x14019f960", 0x14019f960), ("ops-zonda 0x14019f9f0", 0x14019f9f0)):
    hits = find_literal_refs(mod, va)
    print(f"  {name}: {len(hits)} попаданий")
    for rva, form, txt in hits[:30]:
        print(f"    {rva:#x} {form}: {txt}")

print("\n=== паттерн ldr [x,#0x60] + blr (косвенный вызов ops+0x60) ===")
hits = find_ldr_off_blr(mod, 0x60)
print(f"  {len(hits)} попаданий")
for a, b, txt in hits[:40]:
    print(f"    {a:#x} -> blr@{b:#x}: {txt}")
