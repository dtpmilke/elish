#!/usr/bin/env python3
"""
build_p2a.py - Build qcdxkm8250-s4a-p2a.unsigned.sys
Base: work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys
Expected Base SHA1:   ddef0c882eb19ec142bae681fff2e16934250a98
Expected Base SHA256: 704d2a96605c516160e5fa06542b0329b9b9a3e1fdda9de6189ed42e77e1ca61

Fix: Eliminate permanent black screen / display deadlock (D+0x1098) after:
  (a) GPU TDR escalation to DxgkDdiResetFromTimeout (0x297dd0)
  (b) Display power-off / wake-up (0x099ea0)

Why it happened:
  Cold boot adopts the working UEFI 7nm C-PHY dual-DSI state ([ctx+0xe08]=1,
  [ctx+0x00c]=2, [ctx+0xdfc]=0) so 0x0988f8 skips DSI PHY/PLL re-init.
  Any display power-off (0x099ea0(dispId, 0)) or ResetFromTimeout display
  teardown/power-cycle (0x297e94 / 0x2980c0) wipes that state, causing qcdx
  v2.4 to attempt 10nm D-PHY/PLL v3.0 programming -> ERR=328(1) on DSI1
  (0x104440) -> infinite CMD_MODE_DMA_DONE wait in 0x0f3b7c holding D+0x1098
  -> DdiControlInterrupt2 deadlock -> win32k global freeze / permanent black screen.

Exact 3-instruction patch (12 bytes + PE checksum):
  1. RVA 0x099f60 (file 0x098560, .text):
     28 c1 2c 91 (add x8, x9, #0xb30) -> 87 00 00 14 (b 0x14009a17c)
     In 0x099ea0(dispId, powerOn=0): return 0 (MDP_STATUS_OK) without powering
     off DSI or clearing [ctx+0x00c]/[ctx+0xdfc]/[ctx+0xe08].
  2. RVA 0x2980c0 (file 0x2040c0, PAGE):
     b8 01 00 34 (cbz w24, 0x1402980f4) -> 0d 00 00 14 (b 0x1402980f4)
     In DxgkDdiResetFromTimeout: skip 0x26b5c0(A+0x3ba8) DISPLAY PoFx/GDSC
     power-cycle during GPU TDR. GPU engines 0..7 still reset normally.
  3. RVA 0x297e94 (file 0x203e94, PAGE):
     c8 01 00 34 (cbz w8, 0x140297ecc) -> 0e 00 00 14 (b 0x140297ecc)
     In DxgkDdiResetFromTimeout: skip 0x2c6198/0x2c64b8 display target teardown
     loop so [[D+0xf50]+0], VSync, and surfaces stay intact across TDR.
"""

import hashlib
import struct
import sys
from pathlib import Path

SRC_PATH = Path("work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys")
DST_PATH = Path("work/dev/p2a/qcdxkm8250-s4a-p2a.unsigned.sys")

EXPECTED_SRC_SHA1 = "ddef0c882eb19ec142bae681fff2e16934250a98"
EXPECTED_SRC_SHA256 = "704d2a96605c516160e5fa06542b0329b9b9a3e1fdda9de6189ed42e77e1ca61"

PATCHES = [
    # (file_offset, rva, expected_orig_hex, new_hex, desc)
    (0x098560, 0x099f60, "28c12c91", "87000014", "0x099ea0(powerOn=0) -> b 0x14009a17c (return 0, keep UEFI DSI state)"),
    (0x2040c0, 0x2980c0, "b8010034", "0d000014", "ResetFromTimeout -> b 0x1402980f4 (skip DISPLAY 0x26b5c0 power-cycle)"),
    (0x203e94, 0x297e94, "c8010034", "0e000014", "ResetFromTimeout -> b 0x140297ecc (skip 0x2c6198/0x2c64b8 target teardown)"),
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
    if not SRC_PATH.exists():
        print(f"FATAL: Source file not found: {SRC_PATH}")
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
    expected_diff_offsets = set(range(chk_offset, chk_offset + 4))

    for file_off, rva, orig_hex, new_hex, desc in PATCHES:
        orig_bytes = bytes(data[file_off:file_off + 4])
        exp_orig = bytes.fromhex(orig_hex)
        new_bytes = bytes.fromhex(new_hex)
        if orig_bytes != exp_orig:
            print(f"FATAL: Mismatch at file 0x{file_off:x} (RVA 0x{rva:x}): got {orig_bytes.hex()}, expected {orig_hex}")
            sys.exit(1)
        data[file_off:file_off + 4] = new_bytes
        expected_diff_offsets.update(range(file_off, file_off + 4))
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
    stray = set(diffs) - expected_diff_offsets
    if stray:
        print(f"FATAL: Stray modifications at: {[hex(x) for x in sorted(stray)]}")
        sys.exit(1)
    print(f"Audit PASS: {len(diffs)} modified bytes (3 instructions + PE checksum), zero stray bytes.")


if __name__ == "__main__":
    main()
