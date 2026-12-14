#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_variants.py — d3c-flicker: сверка вариантов бисекции против v2a.

Для каждого варианта:
 1. diff v2a -> вариант: РОВНО откат одной группы (old-байты) + PE CheckSum.
 2. PE CheckSum в файле == pefile.generate_checksum().
 3. Остальные группы остаются байтами v2a (не тронуты).
 4. sha1.
"""
import hashlib
import os
import struct
import sys

import pefile

ROOT = r"C:\elish-pc\work\dev\d3c-flicker"
V2A = os.path.join(ROOT, "src-d3pep", "qcpep8250.v2a.unsigned.sys")

# полный набор групп (file-off, old=1216d3ca, new=v2a, группа)
GROUPS = [
    (0x1C39F8, bytes.fromhex("00 00 68 09 00 00 00 00"),
     bytes.fromhex("00 00 10 09 00 00 00 00"), "GEM"),
    (0x1309B8, bytes.fromhex("f3 53 be a9"),
     bytes.fromhex("c0 03 5f d6"), "QoS"),
    (0x12E4B0, bytes.fromhex("88 03 00 34"),
     bytes.fromhex("1c 00 00 14"), "B2"),
]
ICB3 = [
    (0x17C98E, bytes.fromhex("32"), bytes.fromhex("35"), "icb3: SH2->SH5"),
    (0x17C996, bytes.fromhex("33"), bytes.fromhex("34"), "icb3: SH3->SH4"),
    (0x17C9AC, bytes.fromhex("53 4e"), bytes.fromhex("43 4f"), "icb3: SN3->CO3"),
    (0x17C9B2, bytes.fromhex("34"), bytes.fromhex("33"), "icb3: SN4->SN3"),
    (0x17C9B6, bytes.fromhex("38"), bytes.fromhex("36"), "icb3: SN8->SN6"),
    (0x17C9BA, bytes.fromhex("39"), bytes.fromhex("37"), "icb3: SN9->SN7"),
    (0x17C9BE, bytes.fromhex("31 31"), bytes.fromhex("38 00"), "icb3: SN11->SN8"),
    (0x17C9C7, bytes.fromhex("34"), bytes.fromhex("32"), "icb3: SN14->SN12"),
    (0x17C9CF, bytes.fromhex("35"), bytes.fromhex("31"), "icb3: SN15->SN11"),
]
VARIANTS = ["v2a-noGEM", "v2a-noQoS", "v2a-noB2"]


def sha1(b):
    return hashlib.sha1(b).hexdigest().upper()


def runs(a, b, lo, hi):
    out = []
    i = lo
    while i < hi:
        if a[i] != b[i]:
            j = i
            while j < hi and a[j] != b[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def main():
    v2a = open(V2A, 'rb').read()
    e_lfanew = struct.unpack_from('<I', v2a, 0x3c)[0]
    cks_off = e_lfanew + 24 + 64
    print(f"v2a: sha1 {sha1(v2a)}, CheckSum-поле @{cks_off:#x}")
    ok_all = True
    for name in VARIANTS:
        path = os.path.join(ROOT, f"qcpep8250.{name}.unsigned.sys")
        blob = open(path, 'rb').read()
        print(f"\n== {name}: {len(blob)} байт, sha1 {sha1(blob)} ==")
        if len(blob) != len(v2a):
            print("  ОШИБКА: размер отличается от v2a")
            ok_all = False
            continue
        # какая группа откачена в этом варианте
        reverted = []
        for off, old, new, grp in GROUPS:
            cur = blob[off:off + len(new)]
            v = v2a[off:off + len(new)]
            if cur == old and v == new:
                reverted.append(grp)
            elif cur != v:
                print(f"  ОШИБКА: группа {grp} изменена НЕ на old-байты: {cur.hex(' ')}")
                ok_all = False
        if len(reverted) != 1:
            print(f"  ОШИБКА: откачено групп {len(reverted)} ({reverted}), ожидалась ровно 1")
            ok_all = False
        else:
            print(f"  откачена группа: {reverted[0]} (байты 1216d3ca)")
        # icb3 должна остаться байтами v2a
        for off, old, new, desc in ICB3:
            cur = blob[off:off + len(new)]
            if cur != new:
                print(f"  ОШИБКА: {desc} не байты v2a: {cur.hex(' ')}")
                ok_all = False
        # полный diff
        rr = runs(v2a, blob, 0, len(v2a))
        print(f"  diff v2a->вариант: {len(rr)} участков")
        exp_offs = {off: (grp, old) for off, old, new, grp in GROUPS}
        for a, b in rr:
            tag = []
            for off, (grp, old) in exp_offs.items():
                if off < b and off + len(old) > a:
                    tag.append(f"{grp}-revert")
            if a <= cks_off < b:
                tag.append("CheckSum")
            print(f"    {a:#010x}..{b:#010x} ({b - a}): {'+'.join(tag) if tag else 'НЕОЖИДАНО'}")
            if not tag:
                ok_all = False
        # CheckSum == pefile
        pe = pefile.PE(data=blob, fast_load=True)
        cks_pe = pe.generate_checksum()
        pe.close()
        cks_file = struct.unpack_from('<I', blob, cks_off)[0]
        st = "OK" if cks_file == cks_pe else "ОШИБКА"
        if st != "OK":
            ok_all = False
        print(f"  CheckSum: файл {cks_file:#x}, pefile {cks_pe:#x} -> {st}")
    print("\n== ИТОГ ==")
    print("  все варианты корректны" if ok_all else "  ЕСТЬ ОШИБКИ")
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
