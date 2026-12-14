# build_p1y.py - p1y = p1x + A650 GMU TCM retention (GENERAL_7) + ENABLE_PDC 0x80000001
#
# База: p1x (SHA1 4cd9c17e206ebbc16135d24edef725aeae5126bd, SHA256 9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce)
#
# Правки (всего 5 dword + PE checksum):
# 1. RVA 0x2bc6d0 (file 0x2286d0): 81000054 (b.ne #0x2bc6e0) -> 04000014 (b #0x2bc6e0)
#    Старт GMU направляется по пути Adreno 650 (+0x1e730).
# 2. RVA 0x22360 (file 0x20960): 00e10300 (0x3e100) -> 30e70100 (0x1e730)
#    Селектор остановки/рестарта адресует правильный регистр A650 GENERAL_7.
# 3. RVA 0x22000 (file 0x20600): 3f6928b8 (str wzr, [x9, x8]) -> 386928b8 (str w24, [x9, x8])
#    При остановке S/R значение retention сохраняется равным 1 (w24=1), как в KGSL.
# 4. RVA 0x2bc4bc (file 0x2284bc): 091440f9 (ldr x9, [x0, #0x28]) -> ec070132 (mov w12, #0x80000001)
#    Загрузка значения с битом 31 (master PDC enable) для Adreno 650.
# 5. RVA 0x2bc4c4 (file 0x2284c4): 2c692ab8 (str w12, [x9, x10]) -> 0c692ab8 (str w12, [x8, x10])
#    Запись 0x80000001 в PDC_GPU_ENABLE_PDC по существующей базе x8 = [ctx+0x28].

import os
import sys
import struct
import hashlib
import ctypes

sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.normpath(os.path.join(HERE, '..'))
SRC = os.path.join(DEV, 'p1x', 'qcdxkm8250-s4a-p1x.unsigned.sys')
DST = os.path.join(HERE, 'qcdxkm8250-s4a-p1y.unsigned.sys')

SRC_SHA256 = '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
SRC_SHA1 = '4cd9c17e206ebbc16135d24edef725aeae5126bd'

PATCHES = [
    {
        'name': 'GENERAL_7_start',
        'rva': 0x2bc6d0,
        'file_off': 0x2286d0,
        'old': bytes.fromhex('81000054'),
        'new': bytes.fromhex('04000014'),
        'desc': 'b.ne #0x2bc6e0 -> b #0x2bc6e0 (Start uses A650 GENERAL_7 path)'
    },
    {
        'name': 'GENERAL_7_stop_selector',
        'rva': 0x22360,
        'file_off': 0x20960,
        'old': bytes.fromhex('00e10300'),
        'new': bytes.fromhex('30e70100'),
        'desc': 'literal 0x3e100 -> 0x1e730 (Stop selector uses A650 GENERAL_7 offset)'
    },
    {
        'name': 'GENERAL_7_retention_persist',
        'rva': 0x22000,
        'file_off': 0x20600,
        'old': bytes.fromhex('3f6928b8'),
        'new': bytes.fromhex('386928b8'),
        'desc': 'str wzr, [x9, x8] -> str w24, [x9, x8] (S/R stop keeps retention=1)'
    },
    {
        'name': 'ENABLE_PDC_bit31_mov',
        'rva': 0x2bc4bc,
        'file_off': 0x2284bc,
        'old': bytes.fromhex('091440f9'),
        'new': bytes.fromhex('ec070132'),
        'desc': 'ldr x9, [x0, #0x28] -> mov w12, #0x80000001'
    },
    {
        'name': 'ENABLE_PDC_bit31_str',
        'rva': 0x2bc4c4,
        'file_off': 0x2284c4,
        'old': bytes.fromhex('2c692ab8'),
        'new': bytes.fromhex('0c692ab8'),
        'desc': 'str w12, [x9, x10] -> str w12, [x8, x10]'
    }
]

def pe_checksum(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    ck = pe + 0x58
    d = bytearray(b)
    d[ck:ck+4] = b'\0\0\0\0'
    if len(d) % 4:
        d += b'\0' * (4 - len(d) % 4)
    s = 0
    for (w,) in struct.iter_unpack('<I', bytes(d)):
        s += w
        s = (s & 0xffffffff) + (s >> 32)
    s = (s & 0xffff) + (s >> 16)
    s = (s & 0xffff) + (s >> 16)
    return (s + len(b)) & 0xffffffff, ck

def imagehlp_checksum(path):
    hs, cs = ctypes.c_uint32(), ctypes.c_uint32()
    try:
        rc = ctypes.windll.imagehlp.MapFileAndCheckSumW(path, ctypes.byref(hs), ctypes.byref(cs))
        if rc == 0:
            return hs.value, cs.value
    except Exception:
        pass
    return None

def main():
    print(f'Reading source binary: {SRC}')
    with open(SRC, 'rb') as f:
        src_bytes = bytearray(f.read())
    
    # 1. Verify source hashes
    src_sha1 = hashlib.sha1(src_bytes).hexdigest()
    src_sha256 = hashlib.sha256(src_bytes).hexdigest()
    assert src_sha1 == SRC_SHA1, f'SRC SHA1 mismatch: got {src_sha1}, expected {SRC_SHA1}'
    assert src_sha256 == SRC_SHA256, f'SRC SHA256 mismatch: got {src_sha256}, expected {SRC_SHA256}'
    print(f'Source verified: SHA1={src_sha1}, SHA256={src_sha256}, size={len(src_bytes)}')

    # 2. Verify source checksum
    calc_ck, ck_off = pe_checksum(src_bytes)
    stored_ck = struct.unpack_from('<I', src_bytes, ck_off)[0]
    assert stored_ck == calc_ck, f'Source PE checksum invalid: stored={hex(stored_ck)}, calc={hex(calc_ck)}'
    print(f'Source PE Checksum valid: {hex(stored_ck)}')

    # 3. Disassembly pre-check with Capstone
    cs = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    dst_bytes = bytearray(src_bytes)

    print('\nVerifying and applying patches:')
    for p in PATCHES:
        off = p['file_off']
        actual = dst_bytes[off:off+4]
        assert actual == p['old'], (
            f"Patch {p['name']} mismatch at 0x{off:x}: expected {p['old'].hex()}, got {actual.hex()}"
        )
        # Capstone pre-check
        insns_before = list(cs.disasm(p['old'], 0x140000000 + p['rva']))
        insn_b_str = f"{insns_before[0].mnemonic} {insns_before[0].op_str}" if insns_before else "data"
        
        # Apply patch
        dst_bytes[off:off+4] = p['new']
        
        # Capstone post-check
        insns_after = list(cs.disasm(p['new'], 0x140000000 + p['rva']))
        insn_a_str = f"{insns_after[0].mnemonic} {insns_after[0].op_str}" if insns_after else "data"
        
        print(f"  [0x{p['rva']:06x} | file 0x{off:06x}] {p['name']}:")
        print(f"     Before: {p['old'].hex()} ({insn_b_str})")
        print(f"     After:  {p['new'].hex()} ({insn_a_str})")
        print(f"     Desc:   {p['desc']}")

    # 4. Update PE Checksum
    new_calc_ck, ck_off = pe_checksum(dst_bytes)
    struct.pack_into('<I', dst_bytes, ck_off, new_calc_ck)
    print(f'\nPE Checksum updated: {hex(stored_ck)} -> {hex(new_calc_ck)}')

    # 5. Write destination
    with open(DST, 'wb') as f:
        f.write(dst_bytes)
    print(f'Wrote destination binary: {DST}')

    # 6. Re-read and verify independently
    with open(DST, 'rb') as f:
        read_back = f.read()
    assert len(read_back) == len(src_bytes), 'Destination size mismatch'
    
    dst_sha1 = hashlib.sha1(read_back).hexdigest()
    dst_sha256 = hashlib.sha256(read_back).hexdigest()
    
    # Verify imagehlp
    ih = imagehlp_checksum(DST)
    if ih:
        assert ih[1] == new_calc_ck, f'imagehlp checksum mismatch: {hex(ih[1])} vs {hex(new_calc_ck)}'
        print(f'imagehlp!MapFileAndCheckSumW verified: {hex(ih[1])}')

    # Byte diff audit
    diffs = [i for i in range(len(src_bytes)) if src_bytes[i] != read_back[i]]
    expected_diff_offsets = set()
    for p in PATCHES:
        for b in range(4):
            expected_diff_offsets.add(p['file_off'] + b)
    for b in range(4):
        expected_diff_offsets.add(ck_off + b)

    # Verify that all differences fall strictly within the expected patch offsets or PE checksum
    assert set(diffs).issubset(expected_diff_offsets), (
        f'Unexpected byte diffs: {set(diffs) - expected_diff_offsets}'
    )
    # Verify that each patch site actually changed at least one byte
    for p in PATCHES:
        site_diffs = [off for off in range(p['file_off'], p['file_off'] + 4) if off in diffs]
        assert site_diffs, f"Patch {p['name']} did not change any bytes!"
    ck_diffs = [off for off in range(ck_off, ck_off + 4) if off in diffs]
    assert ck_diffs, "Checksum did not change any bytes!"
    print(f'Diff audit PASSED: exactly {len(diffs)} bytes changed in {len(PATCHES)} patch locations + PE checksum.')
    print(f'\n=== RESULT p1y UNSIGNED ===')
    print(f'SHA1:   {dst_sha1}')
    print(f'SHA256: {dst_sha256}')
    print(f'Size:   {len(read_back)} bytes')
    print(f'PE Checksum: {hex(new_calc_ck)}')

if __name__ == '__main__':
    main()
