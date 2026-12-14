"""Read-only exact-p1x APRIV/RB audit; outputs bounded assembly and direct refs."""
from pathlib import Path
import hashlib
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_IMM

ROOT=Path(__file__).resolve().parents[4]
path=ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
data=path.read_bytes()
assert hashlib.sha256(data).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=data)
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True;md.skipdata=True
def dis(a,n):
    o=pe.get_offset_from_rva(a)
    print(f'\n===RVA {a:#x} FILE {o:#x}===' )
    for i in md.disasm(data[o:o+n],a):
        print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:9} {i.op_str}')
for a,n in [(0xc7760,0x80),(0xc7a40,0x80),(0x2b4040,0x330),(0x2b4be0,0xa0),(0x2b4da0,0x520),(0x2b50e0,0x120),(0x2b53b0,0x120),(0x2b5540,0x4c0),(0x2b5a00,0x250),(0x2b60b0,0x90),(0x2b6a50,0xa0)]:dis(a,n)
print('\n===RAW LITERALS===')
for rva in [0x2b45f8,0x2b45fc,0x2b5508]:
    print(hex(rva),hex(struct.unpack_from('<I',data,pe.get_offset_from_rva(rva))[0]))
print('\n===EXEC REFS TO FIELD 1b60 AND DIRECT CALLS INIT===')
md.skipdata=True
for section in pe.sections:
    if not section.Characteristics&0x20000000:continue
    blob=section.get_data()
    for i in md.disasm(blob,section.VirtualAddress):
        if not i.id:continue
        if any(o.type==ARM64_OP_MEM and o.mem.disp in (0x1b60,0x2110,0x2008) for o in i.operands):
            print(f'FIELD {i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
        if i.mnemonic in ('bl','b') and i.operands and i.operands[0].type==ARM64_OP_IMM and i.operands[0].imm in (0x2b4040,0x2b4be0):
            print(f'CALL {i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
print('\n===SAVED H FIELD SNAPSHOTS (identity not assumed)===')
for p in sorted((ROOT/'work/runs').glob('*-H.bin')):
    if not any(tag in p.name for tag in ['fwt3c','fwt4a','fwt4b','early','hang']):continue
    b=p.read_bytes()
    if len(b)>=0x1b64:
        print(p.name,'sha256',hashlib.sha256(b).hexdigest(),
              '1138',hex(struct.unpack_from('<I',b,0x1138)[0]),
              '1198',hex(struct.unpack_from('<I',b,0x1198)[0]),
              '1b60',hex(struct.unpack_from('<I',b,0x1b60)[0]))


print('\n===EXACT SETUP LITERALS===')
for rva in [0x2b5c48,0x2b5c58]:
    print(hex(rva),hex(struct.unpack_from('<I',data,pe.get_offset_from_rva(rva))[0]))
print('\n===A640 DONOR DIRECT STORES + NEIGHBORHOOD===')
donor=ROOT/'work/tasks/display-scout-20261114/prior-art/raw/nabu-qcdxkm8150.sys'
dd=donor.read_bytes(); dp=pefile.PE(data=dd)
print(str(donor),'sha256',hashlib.sha256(dd).hexdigest())
for s in dp.sections:
    if not s.Characteristics&0x20000000:continue
    for i in md.disasm(s.get_data(),s.VirtualAddress):
        if not i.id:continue
        if i.mnemonic.startswith('str') and any(o.type==ARM64_OP_MEM and o.mem.disp in (0x2110,0x2008) for o in i.operands):
            a=i.address-0x50; off=dp.get_offset_from_rva(a)
            print('DONOR STORE',hex(i.address))
            for j in md.disasm(dd[off:off+0x70],a):
                print(f'{j.address:08x} {j.bytes.hex():10} {j.mnemonic:9} {j.op_str}')
print('\n===DONOR POLICY LITERALS AND BYTE COMPARISON===')
for a in [0x2b4488,0x2b448c,0x2b5398]:
    print('DONOR LITERAL',hex(a),hex(struct.unpack_from('<I',dd,dp.get_offset_from_rva(a))[0]))
for a,b,n in [(0x2b40d4,0x2b3f64,0x60),(0x2b5114,0x2b4fa4,0x6c)]:
    left=data[pe.get_offset_from_rva(a):pe.get_offset_from_rva(a)+n]
    right=dd[dp.get_offset_from_rva(b):dp.get_offset_from_rva(b)+n]
    print('POLICY_BYTES_IDENTICAL',hex(a),hex(b),hex(n),left==right)
