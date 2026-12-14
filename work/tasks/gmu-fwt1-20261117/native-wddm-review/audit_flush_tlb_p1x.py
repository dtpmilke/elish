from pathlib import Path
import hashlib,struct
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
ROOT=Path(__file__).resolve().parents[4]
p=ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';data=p.read_bytes()
assert hashlib.sha256(data).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=data);md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True;md.skipdata=True

def dis(a,n):
 print('RVA',hex(a));o=pe.get_offset_from_rva(a)
 for i in md.disasm(data[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:9} {i.op_str}')
for a,n in [(0x2af100,0x110),(0x1c61c,0x110),(0x1c8b0,0xb0),(0x1e090,0x150)]:dis(a,n)
for rva in [0x343b30]:
 o=pe.get_offset_from_rva(rva);print('STRING',hex(rva),repr(data[o:o+100].split(b'\x00')[0]))
print('REGISTRY/CALLER BOUNDS')
for a,n in [(0x2aef70,0x190),(0x26c770,0x2b0),(0x26e3d0,0x210),(0x1c040,0xf0),(0x1c580,0xa0),(0x1dfb8,0xe0),(0x1e1d0,0x70)]:dis(a,n)
for needle in [b'SOFTWARE\\QCOM\\Drivers\\DxKMD',b'GRAPHICS',b'DxKMD']:
 print('NEEDLE',repr(needle));start=0
 while True:
  o=data.find(needle,start)
  if o<0:break
  print('RVA',hex(pe.get_rva_from_offset(o)),'raw',hex(o));start=o+1
print('ADDITIONAL BOUNDED CONFIG/TLBI EVIDENCE')
for a,n in [(0x2af02c,0xd4),(0x2aec80,0x100),(0x1bfd0,0xa0),(0x270058,0x190),(0x1dfb8,0xe0),(0x1e1d0,0x70)]:dis(a,n)
for a,n in [(0x342850,0xc0),(0x342b10,0x40),(0x14d690,0x40)]:
 o=pe.get_offset_from_rva(a);print('BYTES',hex(a),repr(data[o:o+n]))
for a in range(0x1e218,0x1e234,4):print('TLB_LITERAL',hex(a),hex(struct.unpack_from('<I',data,pe.get_offset_from_rva(a))[0]))
for a,n in [(0x1c100,0xa0),(0x1c2b8,0x48),(0x270164,0xd8),(0x270240,0x240),(0x1e1d0,0x68),(0x342690,0x30),(0x3428b8,0x38)]:
 if a>=0x342000:
  o=pe.get_offset_from_rva(a);print('CONFIG_STRING',hex(a),repr(data[o:o+n]))
 else:dis(a,n)
print('IMPORTS RELEVANT TO REGISTRY')
for desc in pe.DIRECTORY_ENTRY_IMPORT:
 for i in desc.imports:
  if i.name and any(v in i.name for v in [b'Registry',b'QueryValue',b'AnsiString',b'UnicodeString']):print(hex(i.address-pe.OPTIONAL_HEADER.ImageBase),i.name.decode())
for a,n in [(0x2601f0,0xa0),(0x261b60,0x100),(0x2aebc0,0x98),(0x286088,0xb0)]:dis(a,n)
for a in [0x3426a0,0x194860,0x194960,0x342858]:
 o=pe.get_offset_from_rva(a);print('EXACT_STRING',hex(a),repr(data[o:o+80].split(b'\x00')[0]))
for s in pe.sections:
 if not s.Characteristics&0x20000000:continue
 for i in md.disasm(s.get_data(),s.VirtualAddress):
  if i.id and i.mnemonic in ('adr','adrp') and ('#0x342000' in i.op_str or '#0x194000' in i.op_str):
   if 0x26e000 <=i.address<0x271000 or 0x25f000<=i.address<0x263000:print('ROOT_REF',hex(i.address),i.mnemonic,i.op_str)
for a in [0x342538,0x3425d0,0x3426a0,0x194850,0x194950]:
 o=pe.get_offset_from_rva(a);print('PATH_BYTES',hex(a),repr(data[o:o+100]))
for a,n in [(0x261b60,0xa0),(0x26e638,0x190),(0x286088,0x180),(0x2703c0,0x90),(0x26fa00,0x50)]:dis(a,n)
from capstone.arm64 import ARM64_OP_MEM
print('CONFIG ROOT FIELD WRITERS')
for s in pe.sections:
 if not s.Characteristics&0x20000000:continue
 for i in md.disasm(s.get_data(),s.VirtualAddress):
  if i.id and i.mnemonic.startswith('st') and any(o.type==ARM64_OP_MEM and o.mem.disp in (0x628,0x198) for o in i.operands):
   print('CONFIG_WRITER',hex(i.address),i.mnemonic,i.op_str)
for a,n in [(0x26f9b0,0xe0),(0x286240,0x150)]:dis(a,n)
for a,n in [(0x28637c,0x68),(0x2aebc0,0xc8),(0x2618f0,0xa0),(0x26fa00,0x2c)]:dis(a,n)
for a,n in [(0x342b38,0x80),(0x3426a0,0x8)]:
 o=pe.get_offset_from_rva(a);print('PATH_RAW',hex(a),repr(data[o:o+n]),data[o:o+n].decode('utf-16-le',errors='replace'))
print('SAVED H BIT8')
for p in sorted((ROOT/'work/runs').glob('hang*-H.bin')):
 b=p.read_bytes()
 if len(b)>0x1b64:print(p.name,hashlib.sha256(b).hexdigest(),'H7c',hex(struct.unpack_from('<I',b,0x7c)[0]),'H1080',hex(struct.unpack_from('<Q',b,0x1080)[0]))
for a,n in [(0x2aec00,0x84),(0x1c1ec,0x24),(0x2863d4,0x38)]:dis(a,n)
# Derive both packet variants from literal words and exact emitter bit selections.
def u(a):return struct.unpack_from('<I',data,pe.get_offset_from_rva(a))[0]
for bit in [0,1]:
 bank=0x8a1 if bit else 0x321
 p1=(0x9669>>((bank^0xf00)>>8))&1
 p2=(0x9669>>((bank^0x200)>>8))&1
 packet=[u(0x1e21c if bit else 0x1e218)|(p1<<27),1,u(0x1e220 if bit else 0x1e224)|(p2<<27),1,u(0x1e22c),3,u(0x1e228 if bit else 0x1e230),0,0,1,1,u(0x1e234)]
 print('DERIVED_TLBI_PACKET H1080.bit17',bit,' '.join(f'{v:08x}' for v in packet))
