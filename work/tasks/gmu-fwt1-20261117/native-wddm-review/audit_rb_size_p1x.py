from pathlib import Path
import hashlib,struct
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
from capstone.arm64 import ARM64_OP_MEM
ROOT=Path(__file__).resolve().parents[4]
p=ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';data=p.read_bytes()
assert hashlib.sha256(data).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=data);md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True;md.skipdata=True
def dis(a,n):
 print('RVA',hex(a));o=pe.get_offset_from_rva(a)
 for i in md.disasm(data[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:9} {i.op_str}')
dis(0x2b40d4,0x64)
dis(0x2b5c80,0x480)
print('DIRECT REFERENCES ctx12c8/12e8')
for s in pe.sections:
 if not s.Characteristics&0x20000000:continue
 for i in md.disasm(s.get_data(),s.VirtualAddress):
  if i.id and any(o.type==ARM64_OP_MEM and o.mem.disp in (0x12c8,0x12e8) for o in i.operands):
   print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:9} {i.op_str}')
print('GPU DESCRIPTOR DEREFERENCE WINDOWS')
for a in [0x1a900,0x1e240,0x21e90,0x2ad4b0,0x2b64d0,0x2bc780]:dis(a,0x90)
for p in sorted((ROOT/'work/runs').glob('hang1*-H.bin')):
 b=p.read_bytes();print('CAPTURE',p.name,'sha256',hashlib.sha256(b).hexdigest())
 for o in [0x12c8,0x12d0,0x12d8]:print(hex(o),hex(struct.unpack_from('<Q',b,o)[0]))
 print('12e8',hex(struct.unpack_from('<I',b,0x12e8)[0]))
print('DERIVED_N', (0x4000>>2).bit_length(), 'ENCODED_BYTE_CAPACITY', 4*(2**((0x4000>>2).bit_length()+1)))
print('RING HEADER CONSUMERS')
for a,n in [(0x1a990,0x180),(0x1b190,0x80),(0x1bc30,0x80),(0x1bf80,0x80),(0x1c0b0,0x80),(0x1cbf0,0x90),(0x1cd40,0x80),(0x1d0b0,0x80)]:dis(a,n)

