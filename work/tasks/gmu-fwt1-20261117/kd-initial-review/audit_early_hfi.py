from pathlib import Path
import hashlib
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

ROOT=Path(__file__).resolve().parents[4]
DATA=(ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(DATA).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=DATA)
md=Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail=True
for s in pe.sections:
    print('SECTION',s.Name.decode(errors='replace').rstrip('\0'),hex(s.VirtualAddress),hex(s.Misc_VirtualSize),hex(s.Characteristics))
for a,l in [(0x2bea00,0x380),(0x10920,0x120),(0x21d80,0x100)]:
    off=pe.get_offset_from_rva(a)
    print(f'\n=== RVA{a:#x} FILE{off:#x} ===')
    for i in md.disasm(DATA[off:off+l],a):
        print(f'{i.address:08x} {i.bytes.hex():10s} {i.mnemonic:10s} {i.op_str}')
print('\nCOUNTER REFERENCES BY DISASSEMBLY')
md.skipdata=True
for section in pe.sections:
    if not section.Characteristics & 0x20000000: continue
    for ins in md.disasm(section.get_data(),section.VirtualAddress):
        if '#0x196c' in ins.op_str or '#0x1970' in ins.op_str:
            print(hex(ins.address),ins.bytes.hex(),ins.mnemonic,ins.op_str)
print('IMPORTS')
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    for imp in entry.imports:
        if imp.address-pe.OPTIONAL_HEADER.ImageBase in [0x14a370,0x14a390]:
            print(hex(imp.address-pe.OPTIONAL_HEADER.ImageBase),imp.name)
for a,l in [(0x2be8b0,0x140),(0x2bd950,0x90),(0x2bda00,0x90)]:
    off=pe.get_offset_from_rva(a)
    print(f'\n=== ADDITION RVA{a:#x} ===')
    for ins in md.disasm(DATA[off:off+l],a):
        print(f'{ins.address:08x} {ins.bytes.hex():10s} {ins.mnemonic:10s} {ins.op_str}')
for s in pe.sections:
    if not s.Characteristics & 0x20000000: continue
    for i in md.disasm(s.get_data(),s.VirtualAddress):
        if '#0x196c]' in i.op_str or '#0x1970]' in i.op_str:
            print(f'{i.address:08x} {i.bytes.hex():10s} {i.mnemonic:10s} {i.op_str}')

log=(ROOT/'work/runs/ret1-20261118-kd.log').read_text(encoding='utf-8-sig',errors='replace').splitlines()
for a,b in [(3476,3498),(3620,3663),(3663,3692)]:
    print(f'\n=== LOG LINES{a}..{b} ===')
    for n in range(a-1,min(b,len(log))): print(n+1,log[n])
h=(ROOT/'work/runs/ret1-20261118-H.bin').read_bytes()
for off in [0x196c,0x1970,0x15c8,0x1a30,0x1a34,0x1a38]:
    print('H',hex(off),hex(struct.unpack_from('<I',h,off)[0]))
ring=(ROOT/'work/runs/ret1-20261118-ring-hfi-l0.bin').read_bytes()
for off in range(0,len(ring),40):
    vals=struct.unpack_from('<10I',ring,off)
    if vals[-1] in [0x497,0x4a0,0x2fb7,0xadb,0x5ab,0xc88,0xafb]:
        print('RING',hex(off),' '.join(f'{v:08x}' for v in vals))
