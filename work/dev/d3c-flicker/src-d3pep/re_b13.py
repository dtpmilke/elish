#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
re_b13.py — (D3b) FUN_1400fe7c8: вызывается перед config-writer'ом при бите 0 флага
Source+0x48 (см. re_b12.py, 0xfe454..0xfe464). Смотрим, что она делает:
  - читает ли MMIO MODE/OPMODE/STATUS (т.е. «PLL включён?»);
  - и/или выключает/ставит PLL в standby перед записью конфига.
Плюс: контекст — кто и с какими аргументами её вызывает.
"""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, rva2off, fmt
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

BIN = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.v2a.unsigned.sys"
mod = load(BIN)
base = mod['base']
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True


def disasm_window(rva, size):
    off = rva2off(mod['secs'], rva, size)
    code = mod['data'][off:off + size]
    return list(md.disasm(code, base + rva))


print("=" * 70)
print("FUN_1400fe7c8 (RVA 0xfe7c8) — дамп до ret")
print("=" * 70)
insns = disasm_window(0xfe7c8, 0x180)
for ins in insns:
    print(fmt(ins))
    if ins.mnemonic == 'ret':
        break

print("\n--- чтения (ldr) в FUN_1400fe7c8 ---")
for ins in insns:
    if ins.mnemonic.startswith('ldr'):
        print(f"  {fmt(ins)}")

print("\n--- вызовы (bl/blr) в FUN_1400fe7c8 ---")
for ins in insns:
    if ins.mnemonic in ('bl', 'blr'):
        print(f"  {fmt(ins)}")

print()
print("=" * 70)
print("Кто вызывает FUN_1400fe7c8 (прямые bl)")
print("=" * 70)
from re_tools import find_bl_to
callers = find_bl_to(mod, 0xfe7c8)
for c in callers:
    print(f"  bl из RVA {c:#x}")

print()
print("=" * 70)
print("Контекст вызова 0xfe454..0xfe468 (ещё раз, с комментариями)")
print("=" * 70)
ctx = disasm_window(0xfe42c, 0x80)
for ins in ctx:
    print(fmt(ins))
