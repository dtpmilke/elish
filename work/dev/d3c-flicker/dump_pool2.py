#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dump_pool2.py — d3c-flicker: расширенный дамп.
1. строки master/slave (acm_*) после пула BCM;
2. область group-2 (+0x1a9c20);
3. xref на пул имён (0x17eb60) и на group2.
"""
import struct
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep")
import re_tools as rt

SRC = r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep\qcpep8250.src1216.sys"

def strings_near(mod, rva0, rva1):
    off0 = rt.rva2off(mod['secs'], rva0, rva1 - rva0)
    blob = mod['data'][off0:off0 + (rva1 - rva0)]
    out = []
    i = 0
    while i < len(blob):
        if 32 <= blob[i] < 127:
            j = i
            while j < len(blob) and 32 <= blob[j] < 127:
                j += 1
            if j < len(blob) and blob[j] == 0 and (j - i) >= 2:
                out.append((rva0 + i, blob[i:j].decode()))
            i = j + 1
        else:
            i += 1
    return out

def dump_region(mod, rva0, rva1, label):
    print(f"\n===== {label}: RVA {rva0:#x}..{rva1:#x} =====")
    off0 = rt.rva2off(mod['secs'], rva0, rva1 - rva0)
    if off0 is None:
        print("  вне raw")
        return
    blob = mod['data'][off0:off0 + (rva1 - rva0)]
    for i in range(0, len(blob), 16):
        chunk = blob[i:i + 16]
        hexs = ' '.join(f"{b:02x}" for b in chunk)
        asc = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        print(f"  {rva0 + i:08x}: {hexs:<48s} {asc}")

def qwords(mod, rva0, n):
    off0 = rt.rva2off(mod['secs'], rva0, 8 * n)
    out = []
    for k in range(n):
        out.append(struct.unpack_from('<Q', mod['data'], off0 + 8 * k)[0])
    return out

def main():
    m = rt.load(SRC)
    base = m['base']
    # 1. строки после пула (master/slave имена)
    print("--- строки 0x17ebd0..0x17f200 ---")
    for rva, s in strings_near(m, 0x17ebd0, 0x17f200):
        print(f"  {rva:#x}: '{s}'")

    # 2. group-2 область
    dump_region(m, 0x1A9BE0, 0x1A9D20, "group2 area +0x1a9c20")

    # 3. xref на адрес пула (VA = base + rva). Ищем ADRP/ADD и LDR-literal.
    for target_rva in (0x17EB60, 0x17EB8C, 0x17EBAC, 0x17EBC4, 0x1A9C20, 0x17EBD8):
        va = base + target_rva
        hits = rt.find_literal_refs(m, va, '.text')
        print(f"\n--- xref на {target_rva:#x} (VA {va:#x}): {len(hits)} шт (text) ---")
        for rva, form, s in hits[:20]:
            print(f"  {rva:#x} {form}: {s}")
        # также .data и .rdata? find_literal_refs работает по секции
        for sec in ('.rdata', '.data'):
            hits2 = rt.find_literal_refs(m, va, sec)
            if hits2:
                print(f"  [{sec}] {len(hits2)} шт:")
                for rva, form, s in hits2[:10]:
                    print(f"    {rva:#x} {form}: {s}")

if __name__ == '__main__':
    main()
