#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dump_pool.py — d3c-flicker: дамп пула BCM-имён (RVA 0x17EB8E..) и окрестностей.
Только чтение бинаря. Сравнение src1216 vs v2a.
"""
import struct
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep")
import re_tools as rt

SRC = r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep\qcpep8250.src1216.sys"
V2A = r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep\qcpep8250.v2a.unsigned.sys"

def dump_region(mod, rva0, rva1, label):
    print(f"\n===== {label}: RVA {rva0:#x}..{rva1:#x} =====")
    off0 = rt.rva2off(mod['secs'], rva0, rva1 - rva0)
    if off0 is None:
        print("  вне raw")
        return
    blob = mod['data'][off0:off0 + (rva1 - rva0)]
    # посекционный hex-dump 16 байт + ascii
    for i in range(0, len(blob), 16):
        chunk = blob[i:i + 16]
        hexs = ' '.join(f"{b:02x}" for b in chunk)
        asc = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        print(f"  {rva0 + i:08x}: {hexs:<48s} {asc}")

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

def main():
    a = rt.load(SRC)
    b = rt.load(V2A)
    # 1. область пула имён: kd-отчёт говорит про 0x17eb8e..0x17ebd1; расширим
    dump_region(a, 0x17E800, 0x17EC00, "src1216 name pool area")
    dump_region(b, 0x17E800, 0x17EC00, "v2a name pool area")
    print("\n--- строки в 0x17E800..0x17EC00 (src1216) ---")
    for rva, s in strings_near(a, 0x17E800, 0x17EC00):
        mark = "  <-- PATCHED POS" if 0x17EB8E <= rva <= 0x17EBD1 else ""
        print(f"  {rva:#x}: '{s}'{mark}")
    print("\n--- строки в 0x17E800..0x17EC00 (v2a) ---")
    for rva, s in strings_near(b, 0x17E800, 0x17EC00):
        mark = "  <-- PATCHED POS" if 0x17EB8E <= rva <= 0x17EBD1 else ""
        print(f"  {rva:#x}: '{s}'{mark}")

if __name__ == '__main__':
    main()
