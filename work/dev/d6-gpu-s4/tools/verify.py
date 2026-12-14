#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify: diff s4a/s4b против s3 — только ожидаемые байты + поле PE CheckSum.
Нормализует CheckSum в обеих копиях (зануляет) и сверяет остальной файл байт-в-байт.
"""
import os
import sys

import pefile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "out")
SRC = os.path.join(OUT, "qcdxkm8250.s3-base.unsigned.sys")

EXPECT = {
    "s4a": {"rva": 0x2B5594, "old": bytes.fromhex("08 00 00 14"), "new": bytes.fromhex("09 00 00 14")},
    "s4b": {"rva": 0x2B4E84, "old": bytes.fromhex("a7 01 00 94"), "new": bytes.fromhex("1f 20 03 d5")},
}


def checksum_span(path):
    """(offset, 4) поля CheckSum (PE32+ OptionalHeader+0x40)."""
    pe = pefile.PE(path, fast_load=True)
    return pe.OPTIONAL_HEADER.get_file_offset() + 0x40


def zeroed(path, spans):
    with open(path, "rb") as f:
        b = bytearray(f.read())
    for off, ln in spans:
        for i in range(off, off + ln):
            b[i] = 0
    return bytes(b)


base_cs = checksum_span(SRC)
ok_all = True

for name, exp in EXPECT.items():
    dst = os.path.join(OUT, f"qcdxkm8250.{name}-unsigned.sys")
    pe = pefile.PE(dst, fast_load=True)
    off = pe.get_offset_from_rva(exp["rva"])
    with open(dst, "rb") as f:
        db = f.read()
    with open(SRC, "rb") as f:
        sb = f.read()
    problems = []
    if len(db) != len(sb):
        problems.append(f"size {len(db)} != {len(sb)}")
    got = db[off:off + 4]
    if got != exp["new"]:
        problems.append(f"RVA {exp['rva']:#x}: {got.hex()} != expected {exp['new'].hex()}")
    src_at = sb[off:off + 4]
    if src_at != exp["old"]:
        problems.append(f"base at {exp['rva']:#x}: {src_at.hex()} != expected-old {exp['old'].hex()}")
    # CheckSum: должен совпадать с generate_checksum()
    cs_off = checksum_span(dst)
    pe2 = pefile.PE(dst, fast_load=True)
    want = pe2.generate_checksum()
    have = pe2.OPTIONAL_HEADER.CheckSum
    if want != have:
        problems.append(f"CheckSum {have:#x} != generate_checksum() {want:#x}")
    # байт-в-байт с нулевым CheckSum: разницы только в патче
    spans = [(off, 4), (cs_off, 4), (base_cs, 4)]
    nb = zeroed(dst, spans)
    nbs = zeroed(SRC, spans)
    diffs = [i for i in range(min(len(nb), len(nbs))) if nb[i] != nbs[i]]
    for i in diffs:
        if not (off <= i < off + 4):
            problems.append(f"unexpected diff at fileoff {i:#x} ({nbs[i]:02x} -> {nb[i]:02x})")
    print(f"[{name}] patch@RVA {exp['rva']:#x} fileoff {off:#x}: {exp['old'].hex()} -> {got.hex()}")
    print(f"[{name}] CheckSum @fileoff {cs_off:#x} = {have:#x} (generate_checksum={want:#x})")
    print(f"[{name}] diffs vs base (excl CheckSum/patch): {len([d for d in diffs if not (off<=d<off+4)])}")
    if problems:
        ok_all = False
        for p in problems:
            print(f"[{name}] FAIL: {p}")
    else:
        print(f"[{name}] OK")

print("VERIFY:", "PASS" if ok_all else "FAIL")
sys.exit(0 if ok_all else 1)
