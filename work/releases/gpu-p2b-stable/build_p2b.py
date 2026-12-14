#!/usr/bin/env python3
"""
build_p2b.py - Build qcdxkm8250-s4a-p2b.unsigned.sys
Base: work/dev/p2a/qcdxkm8250-s4a-p2a.unsigned.sys
Expected Base SHA1:   842c50e38875c166611e024db77bd1270f732d1e
Expected Base SHA256: c74b66400bbd724d8a8c2083837b257b4dc5ed040c3f9eb37304bba03bb05f70

Fix (1 instruction on top of p2a):
  RVA 0x263ef0 (file 0x1cfef0, PAGE):
  09 01 19 32 (orr w9, w8, #0x80) -> e9 03 08 2a (mov w9, w8)
  In GetStandardAllocationDriverData (GDI type 2 = STAGING_CPUVISIBLE):
  Stop unconditionally forcing Cached (bit 7 -> AllocationInfoFlags.Cached) on
  non-coherent elish platform (p1j), preventing stale CPU-cached font glyphs
  (striped/corrupted text) when GPU reads from DRAM.
"""

import hashlib
import struct
import sys
from pathlib import Path

SRC_PATH = Path("work/dev/p2a/qcdxkm8250-s4a-p2a.unsigned.sys")
DST_PATH = Path("work/dev/p2b/qcdxkm8250-s4a-p2b.unsigned.sys")

EXPECTED_SRC_SHA1 = "842c50e38875c166611e024db77bd1270f732d1e"
EXPECTED_SRC_SHA256 = "c74b66400bbd724d8a8c2083837b257b4dc5ed040c3f9eb37304bba03bb05f70"

FILE_OFF = 0x1CFEF0
RVA = 0x263EF0
ORIG_HEX = "09011932"  # orr w9, w8, #0x80
NEW_HEX = "e903082a"   # mov w9, w8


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
    print(f"Patched file 0x{FILE_OFF:x} (RVA 0x{RVA:x}): {ORIG_HEX} -> {NEW_HEX} (mov w9, w8)")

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
