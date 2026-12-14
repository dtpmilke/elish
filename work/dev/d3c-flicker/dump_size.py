#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dump_size.py — d3c-flicker: определение размера записи и списка 25 BCM.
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
    print(f"\n===== {label} @ {rva0:#x} ({n} qwords) =====")
    for k in range(n):
        q = struct.unpack_from('<Q', m['data'], off0 + 8 * k)[0]
        print(f"  {rva0 + 8*k:08x}: {q:016x}{tag_qword(m, q)}")

def main():
    m = rt.load(SRC)
    dump_qwords(m, 0x1b8e50, 20, "MM0-B record from start")
    dump_qwords(m, 0x1a6a60, 26, "possible 25-BCM list @0x1a6a60")
    dump_qwords(m, 0x1b03e0, 17, "before BCM ptr array 0x1b0460 (find ACV/ALC/MC0/SH0)")

if __name__ == '__main__':
    main()
