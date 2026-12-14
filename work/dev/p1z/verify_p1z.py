#!/usr/bin/env python3
"""
verify_p1z.py - Независимая верификация qcdxkm8250-s4a-p1z.unsigned.sys
"""

import sys
import struct
import hashlib
from pathlib import Path

P1Z_PATH = Path("work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys")
P1Y_PATH = Path("work/dev/p1y/qcdxkm8250-s4a-p1y.unsigned.sys")
P1X_PATH = Path("work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys")

EXPECTED_P1Z_SHA1 = "ddef0c882eb19ec142bae681fff2e16934250a98"
EXPECTED_P1Z_SHA256 = "704d2a96605c516160e5fa06542b0329b9b9a3e1fdda9de6189ed42e77e1ca61"
EXPECTED_PE_CHECKSUM = 0x002c894d

def main():
    if not P1Z_PATH.exists():
        print(f"FATAL: {P1Z_PATH} not found")
        sys.exit(1)

    p1z_data = P1Z_PATH.read_bytes()
    sha1 = hashlib.sha1(p1z_data).hexdigest()
    sha256 = hashlib.sha256(p1z_data).hexdigest()

    print(f"p1z SHA1:   {sha1}")
    print(f"p1z SHA256: {sha256}")

    assert sha1 == EXPECTED_P1Z_SHA1, "SHA1 mismatch!"
    assert sha256 == EXPECTED_P1Z_SHA256, "SHA256 mismatch!"
    assert len(p1z_data) == 2905088, "File size mismatch!"

    # Verify PE Checksum in header
    pe_offset = struct.unpack('<I', p1z_data[0x3c:0x40])[0]
    pe_chk = struct.unpack('<I', p1z_data[pe_offset+0x58:pe_offset+0x5c])[0]
    print(f"PE Checksum in header: 0x{pe_chk:08x}")
    assert pe_chk == EXPECTED_PE_CHECKSUM, "PE Checksum mismatch!"

    # Verify instructions in p1z:
    # 1. DDRHighestBankBit = 15 at 0x1ffb38:
    assert p1z_data[0x1ffb38:0x1ffb3c] == bytes.fromhex("e9018852"), "0x1ffb38 instruction mismatch!"
    print("Verification site 0x1ffb38: mov w9, #0x400f (DDRHighestBankBit = 15) PASS")

    # 2. Stage 1 fixes inherited from p1y:
    # File offset 0x2286d0 (RVA 0x2bc6d0): b #0x2bc6e0 (04000014)
    assert p1z_data[0x2286d0:0x2286d4] == bytes.fromhex("04000014"), "0x2286d0 instruction mismatch!"
    # File offset 0x20960 (RVA 0x22360): literal 0x1e730 (30e70100)
    assert p1z_data[0x20960:0x20964] == bytes.fromhex("30e70100"), "0x20960 literal mismatch!"
    # File offset 0x20600 (RVA 0x22000): str w24, [x9, x8] (386928b8)
    assert p1z_data[0x20600:0x20604] == bytes.fromhex("386928b8"), "0x20600 instruction mismatch!"
    # File offset 0x2284bc (RVA 0x2bc4bc): mov w12, #0x80000001 (ec070132)
    assert p1z_data[0x2284bc:0x2284c0] == bytes.fromhex("ec070132"), "0x2284bc instruction mismatch!"
    # File offset 0x2284c4 (RVA 0x2bc4c4): str w12, [x8, x10] (0c692ab8)
    assert p1z_data[0x2284c4:0x2284c8] == bytes.fromhex("0c692ab8"), "0x2284c4 instruction mismatch!"
    print("Stage 1 sites (GENERAL_7 cold start, stop literal, S/R retention, PDC bit 31) PASS")

    # Diff against p1y:
    p1y_data = P1Y_PATH.read_bytes()
    diffs_p1y = [i for i in range(len(p1z_data)) if p1z_data[i] != p1y_data[i]]
    expected_diff_p1y = set(range(0x1ffb38, 0x1ffb3c)) | set(range(pe_offset+0x58, pe_offset+0x5c))
    assert set(diffs_p1y).issubset(expected_diff_p1y), "Stray diffs against p1y detected!"
    print(f"Diff against p1y: exactly {len(diffs_p1y)} bytes in target site + checksum, zero stray diffs. PASS")

    print("\nALL VERIFICATIONS PASSED: qcdxkm8250-s4a-p1z.unsigned.sys is 100% valid.")

if __name__ == '__main__':
    main()
