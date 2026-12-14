"""Offline disassembly using exact payload maps. No device or patch writes."""
from pathlib import Path
import hashlib
import struct
import importlib.util
import pefile
from capstone import Cs, CS_ARCH_ARM, CS_ARCH_ARM64, CS_MODE_THUMB, CS_MODE_MCLASS, CS_MODE_ARM
from firmware_layout import parse_blocks, address_to_offset

root = Path(__file__).resolve().parents[3]
fw = (root / 'work/dev/d6-gpu/a650_gmu.bin').read_bytes()
driver = (root / 'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(fw).hexdigest() == 'df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
assert hashlib.sha256(driver).hexdigest() == '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
blocks = parse_blocks(fw)
thumb = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
arm = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
pe = pefile.PE(data=driver)
print('TOOLS', {m: bool(importlib.util.find_spec(m)) for m in ['capstone', 'keystone', 'unicorn', 'pefile']})
for b in blocks:
    print('BLOCK', hex(b.address), hex(b.size), b.kind, hex(b.value), 'file', hex(b.payload))
for address, length, label in [
    (0x1c84, 0x28, 'IRQ handler'), (0x1dc0, 0x60, 'IRQ registration'),
    (0x22a4, 0xc0, 'journal writer'), (0x60fc, 0x50, 'HFI read loop'),
    (0x6600, 0xb0, 'queue read'), (0x700c, 0x50, 'queue wrapper'),
    (0x328c, 0x38, 'NVIC trigger'), (0x1c00, 0x84, 'IRQ neighbours')]:
    offset = address_to_offset(blocks, address, length)
    print(f'\n=== {label} VA={address:#x} FILE={offset:#x} ===')
    for i in thumb.disasm(fw[offset:offset+length], address):
        print(f'{i.address:08x} {i.bytes.hex():10s} {i.mnemonic:10s} {i.op_str}')
for address, length in [(0x2beb68, 0x84), (0x2c7728, 0x50)]:
    offset = pe.get_offset_from_rva(address)
    print(f'\n=== HOST RVA={address:#x} FILE={offset:#x} ===')
    for i in arm.disasm(driver[offset:offset+length], address):
        print(f'{i.address:08x} {i.bytes.hex():10s} {i.mnemonic:10s} {i.op_str}')
