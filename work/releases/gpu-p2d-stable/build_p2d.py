#!/usr/bin/env python3
"""
build_p2d.py - Build qcdxkm8250-s4a-p2d.unsigned.sys
Base: work/dev/p2c/qcdxkm8250-s4a-p2c.unsigned.sys
Expected Base SHA1:   1caabb7add8ad7f949e60242b62708a57d3187ef
Expected Base SHA256: 6675cb65aaf410713ae6d98dc5de8fa12078cf8d20df736e66daf7020c96b3a5

Fix (4 NOPs on top of p2c):
  Skip programming UCHE_GMEM_RANGE_MIN_LO/HI (0xE0B/0xE0C = 0x382c/0x3830) and
  UCHE_GMEM_RANGE_MAX_LO/HI (0xE0D/0xE0E = 0x3834/0x3838) in hw_init, matching
  Android KGSL (adreno_a6xx.c) and Linux mainline (a6xx_gpu.c) for Adreno 650.
  Leaves 0x2b53b8 (mov w10, #0xf) untouched for 0x2b53d0.
"""

import hashlib
import struct
import sys
from pathlib import Path

SRC_PATH = Path("work/dev/p2c/qcdxkm8250-s4a-p2c.unsigned.sys")
DST_PATH = Path("work/dev/p2d/qcdxkm8250-s4a-p2d.unsigned.sys")

EXPECTED_SRC_SHA1 = "1caabb7add8ad7f949e60242b62708a57d3187ef"
EXPECTED_SRC_SHA256 = "6675cb65aaf410713ae6d98dc5de8fa12078cf8d20df736e66daf7020c96b3a5"

NOP_HEX = "1f2003d5"
PATCHES = [
    (0x22139c, 0x2b539c, "0b2d38b9", NOP_HEX, "NOP str w11, [x8, #0x382c] (UCHE_GMEM_RANGE_MIN_LO)"),
    (0x2213ac, 0x2b53ac, "0a3138b9", NOP_HEX, "NOP str w10, [x8, #0x3830] (UCHE_GMEM_RANGE_MIN_HI)"),
    (0x2213bc, 0x2b53bc, "2c3538b9", NOP_HEX, "NOP str w12, [x9, #0x3834] (UCHE_GMEM_RANGE_MAX_LO)"),
    (0x2213c4, 0x2b53c4, "283938b9", NOP_HEX, "NOP str w8,  [x9, #0x3838] (UCHE_GMEM_RANGE_MAX_HI)"),
]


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
    expected_offsets = set(range(chk_offset, chk_offset + 4))

    for file_off, rva, orig_hex, new_hex, desc in PATCHES:
        orig = bytes(data[file_off:file_off + 4])
        if orig != bytes.fromhex(orig_hex):
            print(f"FATAL: Mismatch at 0x{file_off:x}: got {orig.hex()}, expected {orig_hex}")
            sys.exit(1)
        data[file_off:file_off + 4] = bytes.fromhex(new_hex)
        expected_offsets.update(range(file_off, file_off + 4))
        print(f"Patched file 0x{file_off:x} (RVA 0x{rva:x}): {orig_hex} -> {new_hex} | {desc}")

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

    diffs = [i for i in range(len(src_raw)) if src_raw[i] != data[i]]
    stray = set(diffs) - expected_offsets
    if stray:
        print(f"FATAL: Stray modifications at: {[hex(x) for x in sorted(stray)]}")
        sys.exit(1)
    print(f"Audit PASS: {len(diffs)} modified bytes (4 NOPs + PE checksum), zero stray bytes.")


if __name__ == "__main__":
    main()
