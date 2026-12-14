#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
xref2.py — d3c-flicker: xref на массив BCM 0x1b0440, контейнер 0x1a9c20,
и разведка структур 0x19bbe8 / 0x1a5e40 (из записей qxm_mdp0).
"""
import struct
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep")
import re_tools as rt

SRC = r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep\qcpep8250.src1216.sys"

def tag_qword(m, q):
    base = m['base']
    if base <= q < base + 0x250000:
        rva = q - base
        o = rt.rva2off(m['secs'], rva, 40)
        if o is not None:
            raw = m['data'][o:o + 40]
            if all(32 <= b < 127 or b == 0 for b in raw[:8]) and raw[0] != 0:
                s = raw.split(b'\x00')[0].decode(errors='replace')
                return f"  -> '{s}'"
            q2 = struct.unpack_from('<Q', m['data'], o)[0]
            if base <= q2 < base + 0x250000:
                o2 = rt.rva2off(m['secs'], q2 - base, 32)
                if o2 is not None:
                    raw2 = m['data'][o2:o2 + 32]
                    if all(32 <= b < 127 or b == 0 for b in raw2[:8]) and raw2[0] != 0:
                        s2 = raw2.split(b'\x00')[0].decode(errors='replace')
                        return f"  -> rec@{rva:#x} name='{s2}'"
            return f"  -> [{rva:#x}]"
    return ""

def dump_qwords(m, rva0, n, label):
    off0 = rt.rva2off(m['secs'], rva0, 8 * n)
    if off0 is None:
        print(f"\n===== {label} @ {rva0:#x}: вне raw =====")
        return
    print(f"\n===== {label} @ {rva0:#x} ({n} qwords) =====")
    for k in range(n):
        q = struct.unpack_from('<Q', m['data'], off0 + 8 * k)[0]
        print(f"  {rva0 + 8*k:08x}: {q:016x}{tag_qword(m, q)}")

def main():
    m = rt.load(SRC)
    base = m['base']
    for target_rva, label in [(0x1B0440, "BCM array 0x1b0440"), (0x1A9C20, "group2 container"),
                              (0x1A6A60, "list 0x1a6a60"), (0x1B6848, "list 0x1b6848")]:
        va = base + target_rva
        hits = rt.find_literal_refs(m, va, '.text')
        print(f"\n--- xref .text на {target_rva:#x}: {len(hits)} ---")
        for rva, form, s in hits[:15]:
            print(f"  {rva:#x} {form}: {s}")
    # структуры из записей qxm_mdp0
    dump_qwords(m, 0x19BBD0, 20, "struct @0x19bbe8 (mdp0 rec A +0x20)")
    dump_qwords(m, 0x1A5E20, 12, "struct @0x1a5e40 (mdp0 rec A +0x30)")
    dump_qwords(m, 0x19DA80, 12, "struct @0x19da98 (mdp0 rec B +0x20)")
    dump_qwords(m, 0x1A7580, 12, "struct @0x1a75a0 (mdp0 rec B +0x10)")

if __name__ == '__main__':
    main()
