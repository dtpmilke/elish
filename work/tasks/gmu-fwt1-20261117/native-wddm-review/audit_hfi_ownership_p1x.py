from pathlib import Path
import pefile,hashlib,struct
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
R=Path(__file__).resolve().parents[4];p=R/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';b=p.read_bytes();assert hashlib.sha256(b).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=b);md=Cs(CS_ARCH_ARM64,CS_MODE_ARM);md.detail=True;md.skipdata=True

def dis(a,n):
 print('RVA',hex(a));o=pe.get_offset_from_rva(a)
 for i in md.disasm(b[o:o+n],a):print(f'{i.address:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}')
for a,n in [(0x2be180,0x4b0),(0x2be634,0x180),(0x2bc520,0x160)]:dis(a,n)
print('STATIC QUEUE PROFILE RECORDS; sizeDW at+8, stride20')
for base in [0x1bbf90,0x1bc010]:
 print('PROFILE',hex(base))
 for i in range(4):
  a=base+i*0x20;off=pe.get_offset_from_rva(a);v=struct.unpack_from('<4IQ',b,off);print(hex(a),' '.join(hex(x) for x in v))
for a,n in [(0x2bd270,0x84),(0x2be938,0x1c0),(0x2796f0,0x120),(0x2be40c,0x40)]:dis(a,n)
print('FULL BACKING TEARDOWN + LOG FREE')
for a,n in [(0x2bed18,0x200),(0x2bd1a0,0x180),(0x2796f0,0x250),(0x26a220,0x98)]:dis(a,n)
print('STATIC PROFILES BOUNDED DERIVATION')
for a in [0x1bbf90,0x1bc010]:
 rec=[]
 for i in range(4):
  o=pe.get_offset_from_rva(a+i*0x20);rec.append(struct.unpack_from('<3I',b,o))
 n=sum(x[2]!=0 for x in rec);total=0x28+sum(x[2]*4 for x in rec)+n*0x30;data=((n*0x30+0x18)&~15)+0x10
 print(hex(a),'n',n,'size',hex(total),'headers',hex(n*0x30),'data_begin',hex(data),'data_end',hex(data+sum(x[2]*4 for x in rec)),rec)
 assert n==3 and total==0x30b8 and data==0xb0 and data+0x3000<=total
for a,n in [(0x2bc0f8,0x1a0),(0x2bed18,0x90),(0x2b4be0,0x50)]:dis(a,n)
print('SAVED HANG4 OWNERSHIP STATE')
h=(R/'work/runs/hang4-20261118-walk/source-H.bin').read_bytes()
for o,fmt in [(0x1580,'Q'),(0x15c8,'I'),(0x1080,'Q'),(0x228,'Q'),(0x230,'Q'),(0x1a40,'I'),(0x1a48,'Q'),(0x1a60,'Q'),(0x1a78,'Q')]:print(hex(o),hex(struct.unpack_from('<'+fmt,h,o)[0]))
for a,n in [(0x2bcd90,0x230),(0x2bd120,0x90)]:dis(a,n)
print('DERIVED COMBINED HFI ALLOCATION BOUNDS')
for prof in [0x1bbf90,0x1bc010]:
 rows=[]
 for i in range(4):
  off=pe.get_offset_from_rva(prof+i*0x20);idx,typ,sz=struct.unpack_from('<3I',b,off)
  if not sz:break
  assert idx==i;rows.append((idx,typ,sz))
 n=len(rows);total=0x28+sum(sz*4 for _,_,sz in rows)+n*0x30;data0=((0x18+n*0x30)&~0xf)+0x10;ends=data0+sum(sz*4 for _,_,sz in rows)
 assert n==3 and total==0x30b8 and data0==0xb0 and ends==0x30b0 and ends<=total
 print(hex(prof),'count',n,'shared_size',hex(total),'header',[hex(0x18),hex(0x18+n*0x30)],'data',[hex(data0),hex(ends)],'q_sizes',[hex(sz) for _,_,sz in rows])
