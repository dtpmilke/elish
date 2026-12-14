#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_qcpep_lpi.py — independent verification of the qcpep-lpi outputs.

Verifies both the recommended gated output and the literal (two-patch)
variant: PE checksum, security directory, NOP, notification table, base
relocations and the complete byte diff against the source.

Run: python -I verify_qcpep_lpi.py
"""
from __future__ import annotations

import hashlib
import os
import struct
import sys

SRC = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.src1216.sys"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE_DIR, "out", "qcpep8250-lpi.unsigned.sys")
OUT_LITERAL = os.path.join(BASE_DIR, "out", "qcpep8250-lpi-literal.unsigned.sys")
EXPECTED_SRC_SHA1 = "1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965"
IMAGE_BASE = 0x140000000
TABLE_RVA = 0x187250
NOP_RVA = 0x215624
GATE_RVA = 0x80B54
GATE_OLD = bytes.fromhex("60 15 00 54")
GATE_NEW = bytes.fromhex("ab 00 00 14")
KEEP = {0x01: 0x140080AE0,
        0x22: 0x14007FEB0, 0x23: 0x14007FEE0, 0x24: 0x1400801D0,
        0x25: 0x140080750, 0x26: 0x140080920, 0x27: 0x140080450,
        0x28: 0x1400805D0}
ZERO = [0x09, 0x0A, 0x0B, 0x0C, 0x0E, 0x11, 0x17, 0x18, 0x19, 0x1A,
        0x1F, 0x20, 0x21, 0x29, 0x2A, 0x2B]


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


class PE:
    def __init__(self, data):
        self.d = bytes(data)
        check(self.d[:2] == b"MZ", "no MZ")
        e = u32(self.d, 0x3C)
        check(self.d[e:e + 4] == b"PE\0\0", "no PE")
        coff = e + 4
        self.nsec = u16(self.d, coff + 2)
        self.opt = coff + 20
        self.opt_size = u16(self.d, coff + 16)
        check(u16(self.d, self.opt) == 0x20B, "not PE32+")
        check(u64(self.d, self.opt + 24) == IMAGE_BASE, "ImageBase")
        self.cks_off = self.opt + 64
        self.cks = u32(self.d, self.cks_off)
        self.sec_dir_off = self.opt + 112 + 4 * 8
        self.sec_off, self.sec_size = struct.unpack_from("<II", self.d, self.sec_dir_off)
        self.secs = []
        so = self.opt + self.opt_size
        for i in range(self.nsec):
            o = so + 40 * i
            name = self.d[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ro = struct.unpack_from("<4I", self.d, o + 8)
            self.secs.append((name, va, vs, ro, rs))

    def off(self, rva, n=1):
        for name, va, vs, ro, rs in self.secs:
            if va <= rva and (rva - va) + n <= rs:
                return ro + rva - va
        raise Fail(f"RVA {rva:#x} not in raw data")

    def checksum(self):
        d = bytearray(self.d)
        struct.pack_into("<I", d, self.cks_off, 0)
        n = len(d)
        if n % 2:
            d += b"\0"
        s = 0
        for i in range(0, len(d), 2):
            s += d[i] | (d[i + 1] << 8)
            s = (s & 0xFFFF) + (s >> 16)
        s = (s & 0xFFFF) + (s >> 16)
        return (s + n) & 0xFFFFFFFF

    def relocs(self):
        rva, size = struct.unpack_from("<II", self.d, self.opt + 112 + 5 * 8)
        check(rva and size, "no relocations")
        o = self.off(rva, size)
        end = o + size
        out = []
        while o < end:
            page, bs = struct.unpack_from("<II", self.d, o)
            check(bs >= 8 and bs % 4 == 0 and o + bs <= end, "bad reloc block")
            for k in range((bs - 8) // 2):
                eo = o + 8 + 2 * k
                w = u16(self.d, eo)
                out.append((page + (w & 0xFFF), w >> 12, eo))
            o += bs
        return out


def verify(path, gated):
    tag = "GATED (recommended)" if gated else "LITERAL (no 0x01 gate)"
    print("=" * 78)
    print(f"verify {tag}: {path}")
    print("=" * 78)
    check(os.path.isfile(path), "output missing")
    src = open(SRC, "rb").read()
    out = open(path, "rb").read()
    print(f"source sha1: {hashlib.sha1(src).hexdigest().upper()}")
    print(f"output sha1: {hashlib.sha1(out).hexdigest().upper()}")
    print(f"output size: {len(out)} ({len(out):#x})")
    check(hashlib.sha1(src).hexdigest().upper() == EXPECTED_SRC_SHA1, "source sha1")
    check(len(out) == 0x22C400, "output size")

    sp = PE(src)
    op = PE(out)
    check(op.sec_off == 0 and op.sec_size == 0, "security directory not zero")
    check(op.cks == op.checksum(), f"output checksum {op.cks:#x} != {op.checksum():#x}")
    print(f"PE checksum: stored {op.cks:#010x} = computed {op.checksum():#010x}")

    check(len(out) == sp.sec_off, "output not truncated at certificate")
    check(src[sp.sec_off:sp.sec_off + sp.sec_size] == src[sp.sec_off:],
          "source tail is not exactly the certificate")
    print(f"certificate removed: {sp.sec_size} bytes at 0x{sp.sec_off:x}")

    o = op.off(NOP_RVA, 4)
    check(out[o:o + 4] == bytes.fromhex("1f 20 03 d5"), "NOP missing")
    print(f"NOP at RVA 0x{NOP_RVA:x} (file 0x{o:x})")

    to = op.off(TABLE_RVA, 0x2C * 16)
    for nid in range(0x2C):
        eo = to + nid * 16
        eid, res, h = struct.unpack_from("<IIQ", out, eo)
        check(eid == nid, f"table entry {nid:#x} id field {eid:#x}")
        if nid in KEEP:
            check(h == KEEP[nid], f"kept id {nid:#x}: handler {h:#x}")
        else:
            check(h == 0, f"id {nid:#x}: handler {h:#x} != 0")
    print("table: 0x01 + 0x22..0x28 kept; other entries handler 0")

    rel = op.relocs()
    by_rva = {}
    counts = {}
    for rva, typ, eo in rel:
        counts[rva] = counts.get(rva, 0) + 1
        if rva not in by_rva or (by_rva[rva][0] == 0 and typ != 0):
            by_rva[rva] = (typ, eo)
    for nid in ZERO:
        hrva = TABLE_RVA + nid * 16 + 8
        check(hrva in by_rva, f"id {nid:#x}: no relocation at {hrva:#x}")
        check(by_rva[hrva][0] == 0, f"id {nid:#x}: reloc not ABSOLUTE")
        check(counts.get(hrva) == 1, f"id {nid:#x}: relocation count {counts.get(hrva)}")
    for nid in KEEP:
        hrva = TABLE_RVA + nid * 16 + 8
        check(hrva in by_rva, f"kept id {nid:#x}: no relocation")
        check(by_rva[hrva][0] == 0xA, f"kept id {nid:#x}: reloc not DIR64")
    print("relocations: zeroed handler qwords ABSOLUTE; kept qwords DIR64")

    go = op.off(GATE_RVA, 4)
    if gated:
        check(out[go:go + 4] == GATE_NEW,
              f"gate missing at RVA {GATE_RVA:#x}: {out[go:go+4].hex(' ')}")
        print(f"0x01 gate at RVA 0x{GATE_RVA:x} (file 0x{go:x}): {GATE_NEW.hex(' ')}")
    else:
        check(out[go:go + 4] == GATE_OLD,
              f"unexpected gate at RVA {GATE_RVA:#x}: {out[go:go+4].hex(' ')}")
        print(f"0x01 gate absent (original b.eq at file 0x{go:x})")

    expected = {}

    def mark(off, old, new, desc):
        check(len(old) == len(new), desc)
        for k in range(len(old)):
            key = off + k
            check(key not in expected, f"overlap at 0x{key:x}")
            expected[key] = (old[k], new[k], desc)

    mark(sp.sec_dir_off, src[sp.sec_dir_off:sp.sec_dir_off + 8], b"\0" * 8, "security dir")
    mark(op.cks_off, src[op.cks_off:op.cks_off + 4], out[op.cks_off:op.cks_off + 4], "checksum")
    mark(o, bytes.fromhex("a0 00 00 54"), bytes.fromhex("1f 20 03 d5"), "nop")
    for nid in ZERO:
        hoff = to + nid * 16 + 8
        mark(hoff, src[hoff:hoff + 8], b"\0" * 8, f"handler {nid:#x}")
        hrva = TABLE_RVA + nid * 16 + 8
        reo = by_rva[hrva][1]
        check(u16(src, reo) >> 12 == 0xA, f"id {nid:#x}: source reloc not DIR64")
        mark(reo, src[reo:reo + 2], out[reo:reo + 2], f"reloc {nid:#x}")
    if gated:
        mark(go, GATE_OLD, GATE_NEW, "0x01 gate")

    diffs = []
    for i in range(len(out)):
        if src[i] == out[i]:
            continue
        if i in expected and expected[i][:2] == (src[i], out[i]):
            continue
        diffs.append((i, src[i], out[i]))
    check(not diffs, "unexpected byte diffs: " + ", ".join(f"0x{x:x}" for x, _, _ in diffs[:30]))

    changed = sum(1 for i in range(len(out)) if src[i] != out[i])
    print(f"diff: {changed} changed bytes, all inside the planned patch ranges")
    print(f"PASS: {tag}\n")


def main():
    verify(OUT, True)
    verify(OUT_LITERAL, False)


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        print(f"\nFAIL: {e}", file=sys.stderr)
        sys.exit(1)
