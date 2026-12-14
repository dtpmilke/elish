#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b5.py — (b) дамп таблицы sources и Source-структур (PLL)."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, rva2off
import struct

mod = load()
data = mod['data']
base = mod['base']


def u32(rva):
    return struct.unpack_from('<I', data, rva2off(mod['secs'], rva, 4))[0]


def u64(rva):
    return struct.unpack_from('<Q', data, rva2off(mod['secs'], rva, 8))[0]


def cstr_va(va):
    rva = va - base
    off = rva2off(mod['secs'], rva, 1)
    if off is None:
        return None
    end = data.index(b'\0', off)
    return data[off:end].decode('latin1')


# таблица Source** на 0x1401993d0 (0x12 указателей)
SRCS = 0x1993d0
print("=== Source** @ 0x1401993d0 (RVA 0x1993d0), 18 указателей ===")
ptrs = [u64(SRCS + 8 * i) for i in range(18)]
for i, p in enumerate(ptrs):
    print(f"  [{i:2d}] {p:#x}")

print("\n=== Source-структуры (по gen_sm8250_fix.py: +0 name, +8 flags, +0x10 PLLConfig*, +0x18 n, +0x20 Rail*, +0x28 base PA, +0x30 vote PA, +0x38 vote mask, +0x40 ops, +0x48 halflags) ===")
for i, p in enumerate(ptrs):
    r = p - base
    name_va = u64(r + 0x00)
    flags = u32(r + 0x08)
    cfgp = u64(r + 0x10)
    n = u32(r + 0x18)
    rail = u64(r + 0x20)
    pll_pa = u64(r + 0x28)
    vote_pa = u64(r + 0x30)
    vote_m = u32(r + 0x38)
    ops = u64(r + 0x40)
    hal = u32(r + 0x48)
    nm = cstr_va(name_va)
    print(f"  [{i:2d}] src@{p:#x} name={nm!r:24s} flags={flags:#x} cfg*={cfgp:#x} n={n} rail={rail:#x} "
          f"base={pll_pa:#x} vote={vote_pa:#x}/{vote_m:#x} ops={ops:#x} hal={hal:#x}")

# дамп PLLConfig-массивов (n записей, шаг 0x40)
print("\n=== PLLConfig-записи (шаг 0x40) ===")
for i, p in enumerate(ptrs):
    r = p - base
    cfgp = u64(r + 0x10)
    n = u32(r + 0x18)
    nm = cstr_va(u64(r + 0x00))
    if not cfgp or n == 0 or n > 64:
        print(f"  [{i:2d}] {nm}: cfg*={cfgp:#x} n={n} — пропуск")
        continue
    cr = cfgp - base
    print(f"  [{i:2d}] {nm} @ {cfgp:#x}, n={n}:")
    for k in range(n):
        o = cr + 0x40 * k
        words = [u32(o + 4 * j) for j in range(16)]
        q0 = u64(o)
        q1 = u64(o + 8)
        print(f"      [{k}] +00:{q0:#x} +08:{q1:#x} "
              f"+10:{words[4]:#x} +14:{words[5]:#x} +18:{words[6]:#x} +1c:{words[7]:#x} "
              f"+20:{words[8]:#x} +24:{words[9]:#x} +28:{words[10]:#x} +2c:{words[11]:#x} "
              f"+30:{words[12]:#x} +34:{words[13]:#x} +38:{words[14]:#x} +3c:{words[15]:#x}")
