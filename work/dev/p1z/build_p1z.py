#!/usr/bin/env python3
"""
build_p1z.py - Сборка qcdxkm8250-s4a-p1z.unsigned.sys
База: work/dev/p1y/qcdxkm8250-s4a-p1y.unsigned.sys
SHA1 базы: edfbf24c8929c8f058a36e006ec012545960b7f7

Патч Этапа 2 (Memory Channel Hashing / DDRHighestBankBit):
- RVA 0x293b38 (file 0x1ffb38 in PAGE):
  Было: 09 02 88 52  (mov w9, #0x4010 -> DDRHighestBankBit = 16)
  Стало: e9 01 88 52  (mov w9, #0x400f -> DDRHighestBankBit = 15)
  Назначение: Для Adreno 650 на Snapdragon 870 / LPDDR5 (DDR type 7)
  highest_bank_bit равен 15. Это гарантирует вычисление lower_bit = 2
  во всех 4 контроллерах (A6XX_RB_NC_MODE_CNTL, A6XX_TPL1_NC_MODE_CNTL,
  A6XX_SP_NC_MODE_CNTL, A6XX_UCHE_MODE_CNTL) даже на раннем старте,
  когда куст реестра SOFTWARE еще не смонтирован.
"""

import sys
import struct
import hashlib
from pathlib import Path

SRC_PATH = Path("work/dev/p1y/qcdxkm8250-s4a-p1y.unsigned.sys")
DST_PATH = Path("work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys")

EXPECTED_SRC_SHA1 = "edfbf24c8929c8f058a36e006ec012545960b7f7"

def calc_pe_checksum(data: bytearray, pe_offset: int) -> int:
    chk_offset = pe_offset + 0x58
    saved = data[chk_offset:chk_offset+4]
    data[chk_offset:chk_offset+4] = b'\x00\x00\x00\x00'

    chk = 0
    for (val,) in struct.iter_unpack('<I', bytes(data)):
        chk += val
        chk = (chk & 0xffffffff) + (chk >> 32)
    chk = (chk & 0xffff) + (chk >> 16)
    chk = (chk & 0xffff) + (chk >> 16)
    chk += len(data)
    chk &= 0xffffffff

    data[chk_offset:chk_offset+4] = saved
    return chk

def main():
    if not SRC_PATH.exists():
        print(f"FATAL: Source file not found: {SRC_PATH}")
        sys.exit(1)

    data = bytearray(SRC_PATH.read_bytes())
    src_sha1 = hashlib.sha1(data).hexdigest()
    print(f"Source SHA1: {src_sha1}")
    if src_sha1 != EXPECTED_SRC_SHA1:
        print(f"FATAL: Source SHA1 mismatch! Expected {EXPECTED_SRC_SHA1}")
        sys.exit(1)

    pe_offset = struct.unpack('<I', data[0x3c:0x40])[0]
    chk_offset = pe_offset + 0x58

    # Patch: DDRHighestBankBit = 15
    patch_site = 0x1ffb38
    orig_bytes = data[patch_site:patch_site+4]
    expected_orig = bytes.fromhex("09028852")
    new_bytes = bytes.fromhex("e9018852")

    if orig_bytes != expected_orig:
        print(f"FATAL: Original bytes mismatch at {hex(patch_site)}: {orig_bytes.hex()} vs {expected_orig.hex()}")
        sys.exit(1)

    data[patch_site:patch_site+4] = new_bytes
    print(f"Patched 0x{patch_site:x} (RVA 0x293b38): {orig_bytes.hex()} -> {new_bytes.hex()} (mov w9, #0x400f)")

    # Recalculate PE Checksum
    new_chk = calc_pe_checksum(data, pe_offset)
    print(f"New PE Checksum: 0x{new_chk:08x}")
    data[chk_offset:chk_offset+4] = struct.pack('<I', new_chk)

    DST_PATH.write_bytes(data)
    dst_sha1 = hashlib.sha1(data).hexdigest()
    dst_sha256 = hashlib.sha256(data).hexdigest()

    print(f"Created: {DST_PATH}")
    print(f"Size: {len(data)} bytes")
    print(f"Output SHA1:   {dst_sha1}")
    print(f"Output SHA256: {dst_sha256}")

    # Byte-level diff audit against p1y
    src_raw = SRC_PATH.read_bytes()
    diffs = [i for i in range(len(src_raw)) if src_raw[i] != data[i]]
    expected_diff_offsets = set(range(patch_site, patch_site+4)) | set(range(chk_offset, chk_offset+4))

    print(f"Total modified bytes: {len(diffs)}")
    stray = set(diffs) - expected_diff_offsets
    if stray:
        print(f"FATAL: Stray modifications detected at offsets: {[hex(x) for x in stray]}")
        sys.exit(1)
    print("Audit PASS: Exactly target instruction + PE checksum modified, zero stray bytes!")

if __name__ == '__main__':
    main()
