#!/usr/bin/env python3
"""
build_smmu_hupcf.py - Patch qcsmmu8250.xblfix.unsigned.sys to enable SCTLR.HUPCF=1
Base: data/share/gpu/qcsmmu8250.xblfix.unsigned.sys
Expected Base SHA1: 75a83678... (verified at runtime)

Patch (1 ARM64 instruction + PE checksum):
  RVA 0x00a784 (file 0x009b84, .text, inside FUN_14000a5f8 CB enable):
  08 79 17 12 (and w8, w8, #0xfffffeff) -> 08 01 18 32 (orr w8, w8, #0x100)
  Sets SCTLR.HUPCF=1 (bit 8) so a single transient GPU translation fault does
  not abort all subsequent transactions in the context bank (matching Linux/KGSL).
"""

import hashlib
import struct
import sys
from pathlib import Path

SRC_PATH = Path("data/share/gpu/qcsmmu8250.xblfix.unsigned.sys")
DST_PATH = Path("work/dev/smmu-hupcf/qcsmmu8250-hupcf.unsigned.sys")

FILE_OFF = 0x009B84
RVA = 0x00A784
ORIG_HEX = "08791712"  # and w8, w8, #0xfffffeff
NEW_HEX = "08011832"   # orr w8, w8, #0x100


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
    print(f"Source SHA1:   {hashlib.sha1(src_raw).hexdigest()}")
    print(f"Source SHA256: {hashlib.sha256(src_raw).hexdigest()}")

    data = bytearray(src_raw)
    pe_offset = struct.unpack("<I", data[0x3C:0x40])[0]
    chk_offset = pe_offset + 0x58

    orig = bytes(data[FILE_OFF:FILE_OFF + 4])
    if orig != bytes.fromhex(ORIG_HEX):
        print(f"FATAL: Mismatch at 0x{FILE_OFF:x}: got {orig.hex()}, expected {ORIG_HEX}")
        sys.exit(1)

    data[FILE_OFF:FILE_OFF + 4] = bytes.fromhex(NEW_HEX)
    print(f"Patched file 0x{FILE_OFF:x} (RVA 0x{RVA:x}): {ORIG_HEX} -> {NEW_HEX} (orr w8, w8, #0x100)")

    new_chk = calc_pe_checksum(data, pe_offset)
    data[chk_offset:chk_offset + 4] = struct.pack("<I", new_chk)
    print(f"New PE Checksum: 0x{new_chk:08x}")

    DST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DST_PATH.write_bytes(data)

    print(f"Output SHA1:   {hashlib.sha1(data).hexdigest()}")
    print(f"Output SHA256: {hashlib.sha256(data).hexdigest()}")

    expected_offsets = set(range(FILE_OFF, FILE_OFF + 4)) | set(range(chk_offset, chk_offset + 4))
    diffs = [i for i in range(len(src_raw)) if src_raw[i] != data[i]]
    stray = set(diffs) - expected_offsets
    if stray:
        print(f"FATAL: Stray modifications at: {[hex(x) for x in sorted(stray)]}")
        sys.exit(1)
    print(f"Audit PASS: {len(diffs)} modified bytes (1 instruction + PE checksum), zero stray bytes.")


if __name__ == "__main__":
    main()
