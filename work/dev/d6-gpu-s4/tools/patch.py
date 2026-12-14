#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка вариантов s4a и s4b поверх s3 + PE CheckSum (pefile.generate_checksum).
s4a: RVA 0x2b5594  b 0x2b55b4 -> b 0x2b55b8  (байт 0x08 -> 0x09, один байт)
s4b: RVA 0x2b4e84  bl 0x2b5520 -> nop        (4 байта a7010094 -> 1f2003d5)
"""
import hashlib
import os
import shutil

import pefile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "out", "qcdxkm8250.s3-base.unsigned.sys")
OUT = os.path.join(BASE, "out")

PATCHES = {
    "s4a": {
        "rva": 0x2B5594,
        "old": bytes.fromhex("08 00 00 14"),
        "new": bytes.fromhex("09 00 00 14"),
        "note": "b #0x2b55b4 -> b #0x2b55b8 (пропуск str w8,[x19,#0x1130] в пути провала)",
    },
    "s4b": {
        "rva": 0x2B4E84,
        "old": bytes.fromhex("a7 01 00 94"),
        "new": bytes.fromhex("1f 20 03 d5"),
        "note": "bl #0x2b5520 -> nop (детект по вызову 0x2b4e84 отключён)",
    },
}


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


src_sha = sha1(SRC)
print(f"S3 base: {SRC} sha1={src_sha}")

for name, p in PATCHES.items():
    dst = os.path.join(OUT, f"qcdxkm8250.{name}-unsigned.sys")
    shutil.copyfile(SRC, dst)
    with open(dst, "r+b") as f:
        raw = f.read()
        pe = pefile.PE(dst, fast_load=True)
        off = pe.get_offset_from_rva(p["rva"])
        cur = raw[off:off + len(p["old"])]
        if cur != p["old"]:
            raise SystemExit(f"{name}: unexpected bytes at {p['rva']:#x}: {cur.hex()} != {p['old'].hex()}")
        f.seek(off)
        f.write(p["new"])
    # PE CheckSum
    pe = pefile.PE(dst, fast_load=True)
    cs = pe.generate_checksum()
    pe.OPTIONAL_HEADER.CheckSum = cs
    pe.write(dst)
    # показать смещение поля CheckSum (PE32+ OptionalHeader+0x40)
    cs_field_off = pe.OPTIONAL_HEADER.get_file_offset() + 0x40
    print(f"{name}: {os.path.basename(dst)}")
    print(f"  RVA={p['rva']:#x} fileoff={off:#x} {p['old'].hex()} -> {p['new'].hex()}")
    print(f"  note: {p['note']}")
    print(f"  CheckSum={cs:#010x} @fileoff={cs_field_off:#x}")
    print(f"  sha1={sha1(dst)}")
