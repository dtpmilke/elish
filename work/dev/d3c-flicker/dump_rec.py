#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dump_rec.py — d3c-flicker: дамп записей вокруг указателей на строки.
Показывает формат структур (name_ptr и соседние поля), по 24 qwords.
"""
import struct
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep")
import re_tools as rt

SRC = r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep\qcpep8250.src1216.sys"

def dump_qwords(m, rva0, n, label):
    off0 = rt.rva2off(m['secs'], rva0, 8 * n)
    base = m['base']
    print(f"\n===== {label} @ {rva0:#x} ({n} qwords) =====")
    for k in range(n):
        q = struct.unpack_from('<Q', m['data'], off0 + 8 * k)[0]
        # красивая подпись: если указатель в пределах образа — показать строку
        tag = ""
        if base <= q < base + 0x250000:
            rva = q - base
            o = rt.rva2off(m['secs'], rva, 32)
            if o is not None:
                raw = m['data'][o:o + 32]
                # если похоже на строку
                if all(32 <= b < 127 or b == 0 for b in raw[:8]) and raw[0] != 0:
                    s = raw.split(b'\x00')[0].decode(errors='replace')
                    tag = f"  -> '{s}'"
                else:
                    tag = f"  -> [{rva:#x}]"
        print(f"  {rva0 + 8*k:08x}: {q:016x}{tag}")

def main():
    m = rt.load(SRC)
    # записи вокруг BCM-имён (по 2 из каждых) и master-узлов
    targets = [
        (0x1b0510, 12, "MM0 rec A"),
        (0x1b8e50, 12, "MM0 rec B"),
        (0x1a1940, 12, "MM1 rec A"),
        (0x1a41d0, 12, "MM1 rec B"),
        (0x1a9170, 12, "MM2 rec A"),
        (0x1b9760, 12, "MM2 rec B"),
        (0x1ac560, 12, "qxm_mdp0 rec A"),
        (0x1b2550, 12, "qxm_mdp0 rec B"),
        (0x1aba30, 12, "qxm_mdp1 rec A"),
        (0x1ad870, 12, "qxm_mdp1 rec B"),
        (0x1b8af0, 12, "SH2 rec"),
        (0x1aa1e0, 12, "SH3 rec"),
        (0x1ae2c0, 12, "SN15 rec"),
        (0x1af470, 12, "SN14 rec"),
        (0x1a2d00, 12, "SN8 rec"),
    ]
    for rva, n, label in targets:
        dump_qwords(m, rva - 32, n + 6, label)

if __name__ == '__main__':
    main()
