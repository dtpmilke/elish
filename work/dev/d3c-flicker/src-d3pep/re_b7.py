#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b7.py — (b) контекст найденных косвенных вызовов."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, disasm, fmt

mod = load()

def dump(rva, before, after, label):
    print(f"\n===== {label} @ {rva:#x} (±{before:#x}/{after:#x}) =====")
    for ins in disasm(mod, rva - before, before + after):
        mark = ">>" if ins.address - mod['base'] == rva else "  "
        print(f" {mark}{fmt(ins)}")

# 1) vtable dispatch в PAGE
dump(0x2313ec, 0x80, 0x40, "PAGE: ldr x8,[x8,#0x60]; blr x8")

# 2) два места, где [+0x60] грузится в x1 (аргумент)
dump(0x128634, 0x120, 0x60, ".text: ldr x1,[x20,#0x60]; ... blr x19")
dump(0x147078, 0x120, 0x60, ".text: ldr x1,[x26,#0x60]; ... blr x19")

# 3) стек-слот вызовы: где-то раньше str в [sp,#0x60]
for rva in (0x4e00, 0x1b710, 0x21438, 0x23a04, 0x245c8, 0x2c458, 0x2cc48, 0x2cd98,
            0x45f28, 0x9b30c, 0xaf4c8, 0xba438, 0xbf620, 0xde864):
    dump(rva, 0x60, 0x10, f".text: ldr x8,[sp,#0x60]; blr x8 @ {rva:#x}")
