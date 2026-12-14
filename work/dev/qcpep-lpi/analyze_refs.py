#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_refs.py — scan qcpep8250.src1216.sys for BL call sites to the
perf/domain accessor functions and for literal references to 0x14007FAB0.

Read-only helper for the qcpep-lpi patch; stdlib only.
Run: python -I analyze_refs.py
"""
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inspect_qcpep_lpi import PE, SRC, TABLE_RVA  # noqa: E402

IMAGE_BASE = 0x140000000
TARGETS = {
    0xF3A88: "perf/domain accessor A (0xF3A88)",
    0xF3AE8: "perf/domain accessor B (0xF3AE8; fault at +0x30 = 0xF3B18)",
    0xF3B48: "perf/domain accessor C (0xF3B48)",
    0xF3C58: "perf/domain accessor D (0xF3C58)",
    0xF3A48: "accessor E (0xF3A48)",
    0xF3AA8: "accessor F (0xF3AA8)",
    0xE9C68: "perf-state accessor wrapper (0xE9C68) -> 0xF3AE8",
}


def main():
    pe = PE(SRC)
    text = next(s for s in pe.secs if s["name"] == ".text")
    start = text["va"]
    data = pe.data
    print(f".text RVA {start:#x}..{start + text['vs']:#x}")
    hits = []
    for rva in range(start, start + text["vs"], 4):
        off = pe.rva2off(rva, 4)
        w = struct.unpack_from("<I", data, off)[0]
        if (w & 0xFC000000) != 0x94000000:
            continue
        imm = w & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        tgt = rva + (imm << 2)
        if tgt in TARGETS:
            hits.append((rva, tgt))
    print(f"\nBL call sites into perf/domain accessors: {len(hits)}")
    for rva, tgt in hits:
        off = pe.rva2off(rva, 4)
        print(f"  call at RVA {rva:#x} (file {off:#x}) -> {tgt:#x}  {TARGETS[tgt]}")

    print("\nliteral qword 0x14007FAB0 in file:")
    pat = struct.pack("<Q", IMAGE_BASE + 0x7FAB0)
    pos = 0
    while True:
        p = data.find(pat, pos)
        if p < 0:
            break
        # map file offset back to RVA for a readable location
        rva = None
        for s in pe.secs:
            if s["ro"] <= p < s["ro"] + s["rs"]:
                rva = s["va"] + (p - s["ro"])
                break
        print(f"  file {p:#x}  rva {rva if rva is not None else -1:#x}")
        pos = p + 1

    print("\ntable entries and their handler entry-point RVAs:")
    for nid in range(0x2C):
        eo = pe.rva2off(TABLE_RVA + nid * 16, 16)
        eid, res, h = struct.unpack_from("<IIQ", data, eo)
        if h:
            print(f"  id {nid:#04x}: handler {h:#x} -> RVA {h - IMAGE_BASE:#x}")


if __name__ == "__main__":
    main()
