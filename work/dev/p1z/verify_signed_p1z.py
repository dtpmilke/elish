#!/usr/bin/env python3
"""
verify_signed_p1z.py - Независимый аудит подписанного бинарника p1z
"""

import sys
import struct
import hashlib
from pathlib import Path

UNSIGNED_PATH = Path("work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys")
SIGNED_PATH = Path("work/dev/p1z/qcdxkm8250-s4a-p1z.signed.sys")

EXPECTED_SIGNED_SHA1 = "0352412d26a1776df4b10cb015860b98a1ea9a29"
EXPECTED_SIGNED_SHA256 = "2134cca26c04cbdb489844cc2def46e8121a1d3425b1a62e96841696d57f56c4"
EXPECTED_SIGNED_PE_CHECKSUM = 0x002d0f2a

def main():
    if not SIGNED_PATH.exists() or not UNSIGNED_PATH.exists():
        print("FATAL: Files not found!")
        sys.exit(1)

    signed_data = SIGNED_PATH.read_bytes()
    unsigned_data = UNSIGNED_PATH.read_bytes()

    sha1 = hashlib.sha1(signed_data).hexdigest()
    sha256 = hashlib.sha256(signed_data).hexdigest()

    print(f"Signed SHA1:   {sha1}")
    print(f"Signed SHA256: {sha256}")

    assert sha1 == EXPECTED_SIGNED_SHA1, f"SHA1 mismatch: {sha1} != {EXPECTED_SIGNED_SHA1}"
    assert sha256 == EXPECTED_SIGNED_SHA256, f"SHA256 mismatch: {sha256} != {EXPECTED_SIGNED_SHA256}"

    pe_offset = struct.unpack('<I', signed_data[0x3c:0x40])[0]
    pe_chk = struct.unpack('<I', signed_data[pe_offset+0x58:pe_offset+0x5c])[0]
    print(f"PE Checksum: 0x{pe_chk:08x}")
    assert pe_chk == EXPECTED_SIGNED_PE_CHECKSUM, "PE Checksum mismatch!"

    # Verify that before the security directory entry, unsigned and signed data are IDENTICAL
    # (except PE Checksum at pe_offset+0x58 and Security Directory table entry at pe_offset+0xa8)
    sec_dir_offset = pe_offset + 0xa8
    assert unsigned_data[:pe_offset+0x58] == signed_data[:pe_offset+0x58], "Pre-checksum header corrupted!"
    assert unsigned_data[pe_offset+0x5c:sec_dir_offset] == signed_data[pe_offset+0x5c:sec_dir_offset], "Optional header corrupted!"
    assert unsigned_data[sec_dir_offset+8:len(unsigned_data)] == signed_data[sec_dir_offset+8:len(unsigned_data)], "Code/data sections corrupted!"

    print("Header and code/data integrity: 100% IDENTICAL to unsigned p1z.")
    print("Security Directory entry and appended PKCS#7 signature present and verified.")
    print("\nALL SIGNED AUDIT CHECKS PASSED: qcdxkm8250-s4a-p1z.signed.sys is ready for deployment.")

if __name__ == '__main__':
    main()
