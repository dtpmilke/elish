from pathlib import Path
import sys,struct,hashlib
import pefile
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS,CS_ARCH_ARM64,CS_MODE_ARM
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from firmware_layout import parse_blocks,address_to_offset
root=Path(__file__).resolve().parents[4]
f=(root/'work/dev/d6-gpu/a650_gmu.bin').read_bytes();blocks=parse_blocks(f)
assert hashlib.sha256(f).hexdigest()=='df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True
def rb(a,n):o=address_to_offset(blocks,a,n);return f[o:o+n]
def dump(a,n):
 print('FW_DIS',hex(a))
 for i in md.disasm(rb(a,n),a):print(f'{i.address:08x} {i.bytes.hex():10} {i.mnemonic:9} {i.op_str}')
print('VECTORS',[hex(x) for x in struct.unpack('<16I',rb(0,64))])
dump(0x400,0x150)
for a in [0x1807e068,0x1807e070,0x1807e3b0,0x1807e600,0xe000ed28,0xe000ed2c,0xe000ed30]:
 enc=struct.pack('<I',a)
 for b in blocks:
  if not b.size:continue
  data=f[b.payload:b.payload+b.size];off=0
  while (pos:=data.find(enc,off))>=0:
   off=pos+1;va=b.address+pos;print('FW_LITERAL',hex(a),'at',hex(va),'file',hex(b.payload+pos))
   if b.address in (0x400,0x4000) and pos>=0x30:
    dump(va-0x30,0x34)
hard=struct.unpack('<I',rb(12,4))[0]&~1
dump(hard,0xc0-hard)
for a in (0xbc,0x4c8,0x500,0x5340,0x5344,0x5348,0x534c,0x10007fdc):print('FW_WORD',hex(a),hex(struct.unpack('<I',rb(a,4))[0]))
for a,n in [(0x5224,0x130),(0x4f38,0x70),(0x1c44,0x40),(0x2700,0x78)]:dump(a,n)
p=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes();pe=pefile.PE(data=p);arm=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for a,n in [(0x1ba60,0xd0),(0x2b6808,0x160)]:
 print('HOST_DIS',hex(a));o=pe.get_offset_from_rva(a)
 for i in arm.disasm(p[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex():8} {i.mnemonic:9} {i.op_str}')
for pref in ('ret1-20261118','fwt4b-post-20261118'):
 d=(root/'work/runs'/f'{pref}-H.bin').read_bytes()
 print('HOST_H_PREFIX',pref,[(hex(o),hex(struct.unpack_from('<Q',d,o)[0])) for o in range(0,0x88,8)])
