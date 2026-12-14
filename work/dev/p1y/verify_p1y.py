# verify_p1y.py - Независимый аудит бинарника p1y unsigned
import struct
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SRC = 'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
DST = 'work/dev/p1y/qcdxkm8250-s4a-p1y.unsigned.sys'

with open(SRC, 'rb') as f:
    src = f.read()
with open(DST, 'rb') as f:
    dst = f.read()

assert len(src) == len(dst), 'Size mismatch!'
print(f'Size check: {len(src)} bytes OK')

# 1. PE headers and sections
pe_off = struct.unpack_from('<I', src, 0x3c)[0]
ck_off = pe_off + 0x58

# Check PE header except checksum
assert src[:ck_off] == dst[:ck_off], 'Header before checksum changed!'
assert src[ck_off+4:pe_off+0x100] == dst[ck_off+4:pe_off+0x100], 'Header after checksum changed!'

# 2. Total byte differences
diffs = [i for i in range(len(src)) if src[i] != dst[i]]
print(f'Total differing bytes: {len(diffs)}')

# Check every difference
PATCH_RANGES = [
    (0x2286d0, 4, 'GENERAL_7_start'),
    (0x20960, 4, 'GENERAL_7_stop_selector'),
    (0x20600, 4, 'GENERAL_7_retention_persist'),
    (0x2284bc, 4, 'ENABLE_PDC_bit31_mov'),
    (0x2284c4, 4, 'ENABLE_PDC_bit31_str'),
    (ck_off, 4, 'PE_checksum')
]

for d in diffs:
    found = False
    for off, size, name in PATCH_RANGES:
        if off <= d < off + size:
            found = True
            break
    assert found, f'Unexpected modification at offset 0x{d:06x}!'

print('All byte differences strictly match expected patch sites!')

# 3. Disassembly audit of patched locations
cs = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
print('\nInstruction Audit in Destination Binary:')

# Patch 1: 0x2286d0 (RVA 0x2bc6d0)
code = dst[0x2286d0:0x2286d4]
for insn in cs.disasm(code, 0x1402bc6d0):
    print(f'0x1402bc6d0: {insn.mnemonic} {insn.op_str} (expected: b #0x1402bc6e0)')
    assert insn.mnemonic == 'b' and '2bc6e0' in insn.op_str

# Patch 2: 0x20960 (RVA 0x22360)
val = struct.unpack_from('<I', dst, 0x20960)[0]
print(f'0x140022360: literal 0x{val:05x} (expected: 0x1e730)')
assert val == 0x1e730

# Patch 3: 0x20600 (RVA 0x22000)
code = dst[0x20600:0x20604]
for insn in cs.disasm(code, 0x140022000):
    print(f'0x140022000: {insn.mnemonic} {insn.op_str} (expected: str w24, [x9, x8])')
    assert insn.mnemonic == 'str' and 'w24' in insn.op_str

# Patch 4 & 5: 0x2284bc..0x2284c8
code = dst[0x2284bc:0x2284c8]
for insn in cs.disasm(code, 0x1402bc4bc):
    print(f'0x{insn.address:x}: {insn.mnemonic} {insn.op_str}')

print('\nALL VERIFICATION CHECKS PASSED!')
