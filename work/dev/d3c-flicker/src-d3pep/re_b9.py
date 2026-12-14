#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b9.py — (b) полный разбор функций с vtable-вызовами слота 0x60/0x58."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, disasm, fmt

mod = load()


def dump(rva, size, label):
    print(f"\n===== {label} @ {rva:#x} ({size:#x} байт) =====")
    for ins in disasm(mod, rva, size):
        print(f"  {fmt(ins)}")


# 0xfd7c0 и 0xfe4a0 — соседние функции; ищем их начала по прологам
dump(0xfd700, 0x130, "до/вокруг 0xfd7c0 (slot 0x58)")
dump(0xfe420, 0x130, "до/вокруг 0xfe4a0 (slot 0x60, x0=x19, x1=x22)")
dump(0xf8330, 0x140, "вокруг 0xf83a0/0xf8420 (slot 0x60, vtable +0x20)")
dump(0xf2c50, 0xd0, "вокруг 0xf2cbc (slot 0x58, vtable +0x38)")
