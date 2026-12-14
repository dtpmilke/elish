#!/usr/bin/env python3
"""
build_p2c.py - Build qcdxkm8250-s4a-p2c.unsigned.sys
Base: work/dev/p2b/qcdxkm8250-s4a-p2b.unsigned.sys
Expected Base SHA1:   d488799bdd982daca544552ab5b2113d1e2a3a25
Expected Base SHA256: ca7ca6389691a26ef614e65ea472a4dd5ee49769718cd5ce74b6da6029f57798

Fix (1 instruction on top of p2b):
  RVA 0x263618 (file 0x1cf618, PAGE, inside DxgkDdiCreateAllocation):
  a8 00 00 37 (tbnz w8, #0, #0x26362c) -> 05 00 00 14 (b #0x26362c)
  Skips setting AllocationInfoFlags.Cached (Flags |= 4 at 0x263620..0x263624)
  for ALL allocations (both UMD Direct2D/DirectWrite glyph atlases in Start Menu
  / Search bar and GDI surfaces) on non-coherent elish (p1j), so all CPU-visible
  buffers are Write-Combined (WC) and never suffer stale CPU cache stripes.
"""

import hashlib
import struct
import sys
from pathlib import Path

SRC_PATH = Path("work/dev/p2b/qcdxkm8250-s4a-p2b.unsigned.sys")
DST_PATH = Path("work/dev/p2c/qcdxkm8250-s4a-p2c.unsigned.sys")

EXPECTED_SRC_SHA1 = "d488799bdd982daca544552ab5b2113d1e2a3a25"
EXPECTED_SRC_SHA256 = "ca7ca6389691a26ef614e65ea472a4dd5ee49769718cd5ce74b6da6029f57798"

FILE_OFF = 0x1CF618
RVA = 0x263618
ORIG_HEX = "a8000037"  # tbnz w8, #0, #0x26362c
NEW_HEX = "05000014"   # b #0x26362c (+0x14 = +5 insns)


def calc_pe_checksum(data: bytearray, pe_offset: int) -> int:
    chk_offset = pe_offset + 0x58
    saved = data[chk_offset:chk_offset + 4]
    data[chk_offset:chk_offset + 4] = b"\x00\x00\x00\x00"

    chk = 0
    for (val,) in struct.iter_unpack("<I", bytes(data)):
        chk += val
        chk = (chk & 0xFFFFFFFF) + (chk >> 32)
    chk = (chk & 0xFFFF) + (chk >> 16)
    chk = (chk & 0xFFFF) + (chk >> 16)
    chk += len(data)
    chk &= 0xFFFFFFFF

    data[chk_offset:chk_offset + 4] = saved
    return chk


def main() -> None:
    if not SRC_PATH.exists():
        print(f"FATAL: Source not found: {SRC_PATH}")
        sys.exit(1)

    src_raw = SRC_PATH.read_bytes()
    src_sha1 = hashlib.sha1(src_raw).hexdigest()
    src_sha256 = hashlib.sha256(src_raw).hexdigest()
    print(f"Source SHA1:   {src_sha1}")
    print(f"Source SHA256: {src_sha256}")
    if src_sha1 != EXPECTED_SRC_SHA1 or src_sha256 != EXPECTED_SRC_SHA256:
        print("FATAL: Source hash mismatch!")
        sys.exit(1)

    data = bytearray(src_raw)
    pe_offset = struct.unpack("<I", data[0x3C:0x40])[0]
    chk_offset = pe_offset + 0x58

    orig = bytes(data[FILE_OFF:FILE_OFF + 4])
    if orig != bytes.fromhex(ORIG_HEX):
        print(f"FATAL: Mismatch at 0x{FILE_OFF:x}: got {orig.hex()}, expected {ORIG_HEX}")
        sys.exit(1)

    data[FILE_OFF:FILE_OFF + 4] = bytes.fromhex(NEW_HEX)
    print(f"Patched file 0x{FILE_OFF:x} (RVA 0x{RVA:x}): {ORIG_HEX} -> {NEW_HEX} (b #0x26362c)")

    new_chk = calc_pe_checksum(data, pe_offset)
    print(f"New PE Checksum: 0x{new_chk:08x}")
    data[chk_offset:chk_offset + 4] = struct.pack("<I", new_chk)

    DST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DST_PATH.write_bytes(data)

    dst_sha1 = hashlib.sha1(data).hexdigest()
    dst_sha256 = hashlib.sha256(data).hexdigest()
    print(f"Created:       {DST_PATH} ({len(data)} bytes)")
    print(f"Output SHA1:   {dst_sha1}")
    print(f"Output SHA256: {dst_sha256}")

    expected_offsets = set(range(FILE_OFF, FILE_OFF + 4)) | set(range(chk_offset, chk_offset + 4))
    diffs = [i for i in range(len(src_raw)) if src_raw[i] != data[i]]
    stray = set(diffs) - expected_offsets
    if stray:
        print(f"FATAL: Stray modifications at: {[hex(x) for x in sorted(stray)]}")
        sys.exit(1)
    print(f"Audit PASS: {len(diffs)} modified bytes (1 instruction + PE checksum), zero stray bytes.")


if __name__ == "__main__":
    main()
