#!/usr/bin/env python3
"""
build_p2e.py - Build qcdxkm8250-s4a-p2e.unsigned.sys
Base: work/dev/p2d/qcdxkm8250-s4a-p2d.unsigned.sys
Expected Base SHA1:   a22fa7b504d7489e4156f462ba16e91de3bc10e7
Expected Base SHA256: e60f5017649b6f28fcf04e8b36abfe12ba52b9d7d81b0387af08607fdad5806d

Align remaining A690 hw_init registers with Android KGSL A650:
  1. GBIF table @ file 0x14b980 (.rdata):
     - GBIF_QSB_SIDE0..3 (0x3c03..0x3c06): 0x00050620 -> 0x00071620
     - RBBM_GBIF_CLIENT_QOS_CNTL (0x11):   0x00000000 -> 0x00000003
     - Drop A690-only 0x5ff entry (0x14b9a8): 0x000005ff -> 0x00000000 (terminates table)
  2. PC_DBG_ECO_CNTL (0x9e00) @ file 0x14b9ec (.rdata):
     - 0x00800200 -> 0x00300200
  3. NOP A660/A690-only writes in hw_init (PAGE):
     - RVA 0x2b51d4 (file 0x2211d4): str w14, [x10, #0x26c8] (0x9b2) -> nop
     - RVA 0x2b51dc (file 0x2211dc): str w12, [x11, #0x38f0] (UCHE_CMDQ_CONFIG) -> nop
"""

import hashlib
import struct
import sys
from pathlib import Path

SRC_PATH = Path("work/dev/p2d/qcdxkm8250-s4a-p2d.unsigned.sys")
DST_PATH = Path("work/dev/p2e/qcdxkm8250-s4a-p2e.unsigned.sys")

EXPECTED_SRC_SHA1 = "a22fa7b504d7489e4156f462ba16e91de3bc10e7"
EXPECTED_SRC_SHA256 = "e60f5017649b6f28fcf04e8b36abfe12ba52b9d7d81b0387af08607fdad5806d"

NOP_HEX = "1f2003d5"
PATCHES = [
    (0x14b984, 0x14d584, "20060500", "20160700", "GBIF_QSB_SIDE0: 0x50620 -> 0x71620"),
    (0x14b98c, 0x14d58c, "20060500", "20160700", "GBIF_QSB_SIDE1: 0x50620 -> 0x71620"),
    (0x14b994, 0x14d594, "20060500", "20160700", "GBIF_QSB_SIDE2: 0x50620 -> 0x71620"),
    (0x14b99c, 0x14d59c, "20060500", "20160700", "GBIF_QSB_SIDE3: 0x50620 -> 0x71620"),
    (0x14b9a4, 0x14d5a4, "00000000", "03000000", "RBBM_GBIF_CLIENT_QOS_CNTL: 0 -> 3"),
    (0x14b9a8, 0x14d5a8, "ff050000", "00000000", "Terminate GBIF table (drop A690-only 0x5ff)"),
    (0x14b9ec, 0x14d5ec, "00028000", "00023000", "PC_DBG_ECO_CNTL (0x9e00): 0x800200 -> 0x300200"),
    (0x2211d4, 0x2b51d4, "4ec926b9", NOP_HEX,    "NOP str w14, [x10, #0x26c8] (A690-only 0x9b2)"),
    (0x2211dc, 0x2b51dc, "6cf138b9", NOP_HEX,    "NOP str w12, [x11, #0x38f0] (A660/A690-only UCHE_CMDQ_CONFIG)"),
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
    data[chk_offset:chk_offset + 4] = struct.pack("<I", new_chk)
    print(f"New PE Checksum: 0x{new_chk:08x}")

    DST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DST_PATH.write_bytes(data)

    print(f"Created:       {DST_PATH} ({len(data)} bytes)")
    print(f"Output SHA1:   {hashlib.sha1(data).hexdigest()}")
    print(f"Output SHA256: {hashlib.sha256(data).hexdigest()}")

    diffs = [i for i in range(len(src_raw)) if src_raw[i] != data[i]]
    stray = set(diffs) - expected_offsets
    if stray:
        print(f"FATAL: Stray modifications at: {[hex(x) for x in sorted(stray)]}")
        sys.exit(1)
    print(f"Audit PASS: {len(diffs)} modified bytes (9 sites + PE checksum), zero stray bytes.")


if __name__ == "__main__":
    main()
