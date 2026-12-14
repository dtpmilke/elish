from pathlib import Path
import pefile,hashlib,struct
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
from capstone.arm64 import ARM64_OP_MEM
R=Path(__file__).resolve().parents[4];p=R/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';b=p.read_bytes();assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=b);md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True;md.skipdata=True

def dis(a,n):
 print('RVA',hex(a));o=pe.get_offset_from_rva(a)
 for i in md.disasm(b[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
for a,n in [(0x1b6f0,0x110),(0x1d0a0,0x180),(0x2b40a0,0x220),(0x2aebf8,0x220),(0x25ee08,0x120)]:dis(a,n)
print('DIRECT MMIO OFFSET REFERENCES (identity not assumed)')
for s in pe.sections:
 if not s.Characteristics&0x20000000:continue
 for i in md.disasm(s.get_data(),s.VirtualAddress):
  if i.id and any(o.type==ARM64_OP_MEM and o.mem.disp in [0x24a0,0x24a4,0x24a8,0x24ac,0x24b0,0x24b4,0x2018] for o in i.operands):print(hex(i.address),i.mnemonic,i.op_str)
print('H POINTERS FROM SAVED HANG4')
h=(R/'work/runs/hang4-20261118-walk/source-H.bin').read_bytes()
for o in [0,8,0x10,0x18,0x290,0x298,0x2b0,0x2b8,0x12c8,0x12d0,0x12d8,0x19e8,0x19f8]:print(hex(o),hex(struct.unpack_from('<Q',h,o)[0]))
print('CONSTRUCTOR MAPPING + SHADOW BOUNDS')
for a,n in [(0x2aedb0,0x170),(0x2b5d8c,0x150),(0x25f100,0x200),(0x1a998,0xc0),(0x2b64e8,0x38)]:dis(a,n)
print('H POINTERS IN MEMSTORE CAPTURES')
for p in (R/'work/runs').glob('hang*-memstore.bin'):print(p.name,len(p.read_bytes()),p.read_bytes()[:48].hex())
print('CONFIG TABLE AND MAPPING SETUP FOLLOWUP')
for a in [0x14d4f0,0x14d4f8,0x14d500]:print(hex(a),hex(struct.unpack_from('<Q',b,pe.get_offset_from_rva(a))[0]))
for a,n in [(0x2af1b8,0x100),(0x2b3f90,0xb0),(0x25f300,0x110),(0x1b5c0,0x130)]:dis(a,n)
print('H RESOURCE BINDING AND MEMSTORE ALLOCATION')
for a,n in [(0x2b7210,0x2b0),(0x2b6ed0,0x100),(0x2b61b0,0x80),(0x1b0f0,0xf0)]:dis(a,n)
print('RESOURCE BIND + MEMSTORE ALLOC/FREE')
for a,n in [(0x2ac3c0,0x370),(0x2aceb0,0x70)]:dis(a,n)
print('RESOURCE COPY RAM RECORDS HANG4')
count=struct.unpack_from('<I',h,0x310)[0];print('count',count)
assert count<=58
for i in range(count):
 o=0x310+i*0x38
 name=h[o+0x20:o+0x40].split(b'\0')[0].decode('ascii',errors='replace')
 print(i,name,'cpu',hex(struct.unpack_from('<Q',h,o+8)[0]),'len',hex(struct.unpack_from('<I',h,o+0x10)[0]),'pa',hex(struct.unpack_from('<Q',h,o+0x18)[0]))
for a in [0x3438e8,0x3438f8]:
 off=pe.get_offset_from_rva(a);print('RESOURCE_NAME_LITERAL',hex(a),repr(b[off:off+32].split(b'\0')[0]))
print('RPTR/WPTR SHADOW EXACT CPU CONSUMERS')
for a,n in [(0x1a910,0x90),(0x1aa68,0x100),(0x1e238,0x38),(0x1cd40,0xc0),(0x1cc00,0x68),(0x1b2a0,0x50)]:dis(a,n)
print('SUBMIT w19 TOKEN DATAFLOW WRITERS')
o=pe.get_offset_from_rva(0x1bfe0)
for i in md.disasm(b[o:o+0xc80],0x1bfe0):
 if i.id and i.op_str.startswith('w19,'):print(hex(i.address),i.mnemonic,i.op_str)
print('CAPTURED OPTIONAL STATE FILES')
for name in ['hang4-20261118','hang5-20261118']:
 for tag in ['ring-state','memstore']:
  p=R/f'work/runs/{name}-{tag}.bin'
  if p.exists():print(p.name,len(p.read_bytes()),p.read_bytes().hex())
for a,n in [(0x1c600,0x30),(0x1cba0,0x74),(0x1ab08,0x24)]:dis(a,n)
print('SUBMIT COMPLETION TOKEN CONTEXT')
for a,n in [(0x1c978,0xd8),(0x1b2a0,0x40)]:dis(a,n)
print('MEMSTORE SAVED DATA AVAILABILITY')
for p in sorted((R/'work/runs').glob('hang[345]*.bin')):
 if any(t in p.name for t in ['memstore','ring-state']):print(p.name,len(p.read_bytes()))
