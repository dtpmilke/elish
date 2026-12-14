#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scan_ptrs.py — d3c-flicker: поиск встроенных 8-байтных указателей на строки
пула BCM-имён и master/slave-имён в секциях .data/.rdata/.text.
Строит карту: строка -> [адреса указателей].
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

def main():
    m = rt.load(SRC)
    base = m['base']
    names = strings_near(m, 0x17eb60, 0x17f200)
    # также 25 слотов пула (включая позиции без строк длиной>=2 — уже покрыто)
    want = {base + rva: (rva, s) for rva, s in names}
    print(f"строк-целей: {len(want)}")
    # сканируем все секции
    hits = {}
    for sec in m['secs']:
        blob = m['data'][sec['ro']:sec['ro'] + sec['rs']]
        for i in range(0, len(blob) - 7, 8):
            q = struct.unpack_from('<Q', blob, i)[0]
            if q in want:
                ptr_rva = sec['va'] + i
                s_rva, s = want[q]
                hits.setdefault(s, []).append((ptr_rva, sec['name']))
    for s in sorted(hits, key=lambda x: hits[x][0][0]):
        locs = ', '.join(f"{p:#x}({sec})" for p, sec in hits[s][:8])
        more = f" +{len(hits[s]) - 8}" if len(hits[s]) > 8 else ""
        print(f"  '{s}': {locs}{more}")

if __name__ == '__main__':
    main()
