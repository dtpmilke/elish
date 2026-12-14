#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b10.py — (b) расширенные поля Source (+0x48..+0xB0) и 9-dword config-блобы."""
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
    if not va:
        return None
    off = rva2off(mod['secs'], va - base, 1)
    if off is None:
        return None
    return data[off:data.index(b'\0', off)].decode('latin1')


SRCS = 0x1993d0
ptrs = [u64(SRCS + 8 * i) for i in range(18)]

print("=== Source: поля +0x48..+0xB0 (qword) ===")
for i, p in enumerate(ptrs):
    r = p - base
    nm = cstr_va(u64(r))
    words = []
    for off in range(0x48, 0xB8, 8):
        words.append(f"+{off:#x}={u64(r + off):#x}")
    print(f"  [{i:2d}] {nm:24s} " + " ".join(words))

print("\n=== 9-dword config-блобы: Source+0xA0 ===")
for i, p in enumerate(ptrs):
    r = p - base
    nm = cstr_va(u64(r))
    blob = u64(r + 0xA0)
    if not blob:
        print(f"  [{i:2d}] {nm:24s} +0xA0 = NULL")
        continue
    br = blob - base
    off = rva2off(mod['secs'], br, 0x2c)
    if off is None:
        print(f"  [{i:2d}] {nm:24s} +0xA0 = {blob:#x} — вне raw!")
        continue
    dwords = [u32(br + 4 * k) for k in range(11)]
    print(f"  [{i:2d}] {nm:24s} blob@{blob:#x}: "
          f"cfg={dwords[0]:#010x}/{dwords[1]:#010x}/{dwords[2]:#010x} "
          f"gap={dwords[3]:#010x} "
          f"test={dwords[4]:#010x}/{dwords[5]:#010x}/{dwords[6]:#010x} "
          f"gap={dwords[7]:#010x} "
          f"user={dwords[8]:#010x}/{dwords[9]:#010x}/{dwords[10]:#010x}")

print("\n=== Source+0x78 (текущая PLLConfig*?) и +0x68/+0x70 ===")
for i, p in enumerate(ptrs):
    r = p - base
    nm = cstr_va(u64(r))
    print(f"  [{i:2d}] {nm:24s} +0x68={u64(r + 0x68):#x} +0x70={u64(r + 0x70):#x} +0x78={u64(r + 0x78):#x}")

# сколько байт между Source-структурами (оценка размера)
print("\n=== соседи Source в .data (близкие адреса) ===")
addrs = sorted(ptrs)
for a, b in zip(addrs, addrs[1:]):
    print(f"  {a:#x} .. {b:#x}  шаг {b - a:#x}")
