#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dump_icbid.py — d3c-flicker: дамп ICBID-таблиц (MDP0/MDP1/EBI1) и xref на них.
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

def strings_near(m, rva0, rva1):
    off0 = rt.rva2off(m['secs'], rva0, rva1 - rva0)
    blob = m['data'][off0:off0 + (rva1 - rva0)]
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
    m = rt.load(SRC)
    # 1. строки ICBID вокруг 0x184000 (таблица имён ID)
    print("--- строки 0x184000..0x184800 ---")
    for rva, s in strings_near(m, 0x184000, 0x184800):
        print(f"  {rva:#x}: '{s}'")
    dump_qwords(m, 0x1842C0, 24, "ICBID table around MDP0@0x18431c")
    # 2. xref на строковые адреса ICBID_MASTER_MDP0 (0x18431c в .data — вероятно указатель уже внутри)
    # поищем указатели на строку 0x165e98 (ICBID_MASTER_MDP0 в .rdata?)
    base = m['base']
    for s_rva, name in [(0x165E98, "ICBID_MASTER_MDP0 str"), (0x165EB0, "ICBID_MASTER_MDPS str"),
                        (0x158E48, "ICBID_SLAVE_EBI1 str"), (0x18431c, "data @0x18431c")]:
        va = base + s_rva
        # сканируем все секции на qword=va
        hits = []
        for sec in m['secs']:
            blob = m['data'][sec['ro']:sec['ro'] + sec['rs']]
            for i in range(0, len(blob) - 7, 8):
                q = struct.unpack_from('<Q', blob, i)[0]
                if q == va:
                    hits.append((sec['va'] + i, sec['name']))
        print(f"\nptrs на {s_rva:#x} ({name}): " + ', '.join(f"{p:#x}({s})" for p, s in hits[:10]))

if __name__ == '__main__':
    main()
