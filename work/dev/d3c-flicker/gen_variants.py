#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_variants.py — d3c-flicker: сборка вариантов бисекции поверх v2a.

Каждый вариант = v2a минус ОДНА группа патчей (байты возвращаются к 1216d3ca):
  v2a-noGEM  : GEM-поле 0x1c5bf8 = 0x9680000 (обратно)
  v2a-noQoS  : 0x1315b8 = f3 53 be a9 (prologue стп, функция снова работает)
  v2a-noB2   : 0x12f0b0 = 88 03 00 34 (cbz w8, ...; replay-цикл снова работает)

CheckSum пересчитывается pefile.generate_checksum(). Подписи нет.
Оригиналы не изменяются. Выходы — в C:\\elish-pc\\work\\dev\\d3c-flicker\\.
"""
import hashlib
import os
import sys

import pefile

ROOT = r"C:\elish-pc\work\dev\d3c-flicker"
V2A = os.path.join(ROOT, "src-d3pep", "qcpep8250.v2a.unsigned.sys")

# (file-off, old(=1216d3ca), new(=v2a), имя группы, имя варианта)
REVERTS = [
    (0x1C39F8, bytes.fromhex("00 00 68 09 00 00 00 00"),
     bytes.fromhex("00 00 10 09 00 00 00 00"), "GEM", "v2a-noGEM"),
    (0x1309B8, bytes.fromhex("f3 53 be a9"),
     bytes.fromhex("c0 03 5f d6"), "QoS", "v2a-noQoS"),
    (0x12E4B0, bytes.fromhex("88 03 00 34"),
     bytes.fromhex("1c 00 00 14"), "B2", "v2a-noB2"),
]


def sha1(b):
    return hashlib.sha1(b).hexdigest().upper()


def main():
    data = bytearray(open(V2A, 'rb').read())
    print(f"v2a: {len(data)} байт, sha1 {sha1(bytes(data))}")
    for off, old, new, grp, name in REVERTS:
        cur = bytes(data[off:off + len(new)])
        assert cur == new, f"{name}: по смещению {off:#x} не байты v2a ({cur.hex(' ')})"
        out = bytearray(data)
        out[off:off + len(old)] = old
        # пересчёт PE CheckSum
        pe = pefile.PE(data=bytes(out), fast_load=True)
        cks = pe.generate_checksum()
        pe.close()
        # запись CheckSum вручную: поле по file-off 0x150 (PE32+, e_lfanew=0x3c)
        import struct
        e_lfanew = struct.unpack_from('<I', out, 0x3c)[0]
        cks_off = e_lfanew + 24 + 64
        struct.pack_into('<I', out, cks_off, cks)
        path = os.path.join(ROOT, f"qcpep8250.{name}.unsigned.sys")
        open(path, 'wb').write(bytes(out))
        print(f"{name}: откат группы {grp} по off {off:#x} ({new.hex(' ')} -> {old.hex(' ')})")
        print(f"  CheckSum = {cks:#x} (@{cks_off:#x}), размер {len(out)}")
        print(f"  -> {path}")
        print(f"  sha1 {sha1(bytes(out))}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
