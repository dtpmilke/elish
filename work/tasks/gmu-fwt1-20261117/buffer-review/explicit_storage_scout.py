"""Read-only exact p1x disassembly for explicit storage allocation review."""
from pathlib import Path
import hashlib,pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
root=Path(__file__).resolve().parents[4]
p=root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
d=p.read_bytes()
assert hashlib.sha256(d).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=d);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for start,end,label in [(0x2ab318,0x2ab5d0,'MAP_BACKING'),(0x2ab740,0x2ab8c0,'UNMAP_BACKING'),(0x2ab8c0,0x2ab9b8,'GET_VA_HOST'),(0x2796f0,0x279900,'FREE_IMPLEMENTATION'),(0x2bc7c0,0x2bc900,'START_ALLOC_ORDER')]:
    print(label)
    o=pe.get_offset_from_rva(start)
    for i in cs.disasm(d[o:o+end-start],start):print(f'{i.address:#x}: {i.mnemonic:8} {i.op_str}')
print('ALLOC_FREE_IMPLEMENTATION')
o=pe.get_offset_from_rva(0x279358)
for i in cs.disasm(d[o:o+0x568],0x279358):print(f'{i.address:#x}: {i.mnemonic:8} {i.op_str}')
print('BACKING_VA_ALLOC_AND_MAP')
o=pe.get_offset_from_rva(0x2aadf8)
for i in cs.disasm(d[o:o+0xb80],0x2aadf8):print(f'{i.address:#x}: {i.mnemonic:8} {i.op_str}')
for start,end,label in [(0x26a170,0x26a2e0,'ACTUAL_ALLOC_FREE_CALLBACKS'),(0x2b3e90,0x2b40f0,'MAP_WRAPPER'),(0x2b4c30,0x2b4dd0,'GMU_VA_CONTEXT'),(0x2bc520,0x2bc680,'LOG_ALLOC'),(0x2bd150,0x2bd260,'LOG_FREE'),(0x2ba4e0,0x2ba920,'OTHER_ALLOC')]:
    print('\n'+label)
    o=pe.get_offset_from_rva(start)
    for i in cs.disasm(d[o:o+end-start],start):print(f'{i.address:#x}: {i.mnemonic:8} {i.op_str}')
print('\nIMPORTS')
for desc in pe.DIRECTORY_ENTRY_IMPORT:
    for imp in desc.imports:
        print(hex(imp.address-pe.OPTIONAL_HEADER.ImageBase),(imp.name or b'').decode(),desc.dll.decode())
import struct
h=(root/'work/runs/fwt4a-20261118-H.bin').read_bytes()
print('SAVED_H_POINTERS_FWT4A')
for o in [0x18,0x80,0x88,0x228,0x230,0x1568,0x1a48,0x1a58,0x1a60,0x1a68,0x1a78]:print(hex(o),hex(struct.unpack_from('<Q',h,o)[0]))
print('DOMAIN_NAMES')
for rva in [0x343040,0x343030,0x342fc0]:
    o=pe.get_offset_from_rva(rva);print(hex(rva),repr(d[o:o+32].split(b'\0')[0]))
