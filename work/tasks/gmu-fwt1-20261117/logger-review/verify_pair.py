"""Independent reviewer: no imports from the builder or firmware parser."""
from pathlib import Path
import hashlib,struct,json
import pefile
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS

here=Path(__file__).resolve().parents[1];root=here.parents[2]
sha=lambda b:hashlib.sha256(b).hexdigest()
original=(root/'work/dev/d6-gpu/a650_gmu.bin').read_bytes()
source=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert sha(original)=='df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
assert sha(source)=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
def records(blob):
 pos=0;rows=[]
 while pos<len(blob):
  assert pos+16<=len(blob)
  a,s,k,v=struct.unpack_from('<IIII',blob,pos)
  assert pos+16+s<=len(blob) and a+s<=2**32
  rows.append((a,s,k,v,pos+16,pos))
  pos+=16+s
 assert pos==len(blob)
 return rows
def loc(rows,a,n):
 found=[r[4]+a-r[0] for r in rows if r[1]>0 and r[0]<=a and a+n<=r[0]+r[1]]
 assert len(found)==1,(hex(a),n,found)
 return found[0]
old=records(original); assert len(old)==16
allocation=[r for r in old if r[0]==0x4000 and r[1]==0]
assert len(allocation)==1 and allocation[0][2:4]==(1,0x8000)
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
sp=pefile.PE(data=source)
slot=sp.get_offset_from_rva(0x171790);capacity=0x32ed*4
lo=sp.get_offset_from_rva(0x2bbc24);co=sp.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
assert slot==0x16fb90 and source[slot:slot+len(original)]==original
assert not any(source[slot+len(original):slot+capacity])
assert struct.unpack_from('<I',source,lo)[0]==0x52851277
variants={};summary={}
for name in ('control','journal'):
 fw=(here/f'fwt4-{name}/a650_gmu.bin').read_bytes()
 drv=(here/f'fwt4-{name}/qcdxkm8250.unsigned.sys').read_bytes()
 rows=records(fw);assert len(rows)==len(old)
 assert len(fw)==0xaab0 and len(drv)==len(source)
 for o,n in zip(old,rows):
  assert (o[0],o[2],o[3])==(n[0],n[2],n[3])
  a,s,k,v,p,h=n
  if a==0x4000 and s:
   assert o[1]==0x55d0 and s==0x5e34 and s<=allocation[0][3]
   assert fw[p:p+o[1]]==original[o[4]:o[4]+o[1]]
   assert not any(fw[p+o[1]:p+(0x9e00-a)])
  elif a==0x400 and s:
   assert s==o[1]
   off=loc(rows,0x1c84,4)-p
   assert original[o[4]+off:o[4]+off+4]==bytes.fromhex('04480068')
   assert fw[p:p+off]==original[o[4]:o[4]+off]
   assert fw[p+off+4:p+s]==original[o[4]+off+4:o[4]+s]
  else:
   assert s==o[1] and fw[p:p+s]==original[o[4]:o[4]+s]
 hook=loc(rows,0x1c84,4);cave=loc(rows,0x9e00,0x34)
 jump=list(md.disasm(fw[hook:hook+4],0x1c84))
 assert len(jump)==1 and (jump[0].mnemonic,jump[0].op_str)==('b.w','#0x9e00')
 stub=fw[cave:cave+0x34]
 if name=='journal':
  assert sha(stub)=='b6a69d46cd84bfe8f0860e2c8cc0c24603be97bf5c57c5e4d5d2efc05624cba5'
  assert stub==(here/'fwt4-journal-stub.bin').read_bytes()
 else:
  ins=[(i.mnemonic,i.op_str) for i in md.disasm(stub[:8],0x9e00)]
  assert ins==[('ldr','r0, [pc, #4]'),('ldr','r0, [r0]'),('b.w','#0x1c88')]
  assert struct.unpack_from('<I',stub,8)[0]==0x1807e66c and not any(stub[12:])
 dp=pefile.PE(data=drv)
 assert dp.FILE_HEADER.Machine==0xaa64 and dp.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size==0
 assert dp.verify_checksum()
 assert drv[slot:slot+len(fw)]==fw and not any(drv[slot+len(fw):slot+capacity])
 assert struct.unpack_from('<I',drv,lo)[0]==(0x52800000|((len(fw)//4)<<5)|23)==0x52855597
 changes=[i for i,(x,y) in enumerate(zip(source,drv)) if x!=y]
 assert all(slot<=i<slot+capacity or lo<=i<lo+4 or co<=i<co+4 for i in changes)
 variants[name]=(fw,drv,cave)
 summary[name]={'firmware_sha256':sha(fw),'driver_sha256':sha(drv),'stub_sha256':sha(stub),'changed_pe_bytes':len(changes)}
 assert fw[:cave]==variants['control'][0][:cave] and fw[cave+0x34:]==variants['control'][0][cave+0x34:]
c,j=variants['control'],variants['journal']
assert c[2]==j[2]
pair_changes=[i for i,(x,y) in enumerate(zip(c[1],j[1])) if x!=y]
assert all(slot+c[2]<=i<slot+c[2]+0x34 or co<=i<co+4 for i in pair_changes)
summary['pair']={'changed_driver_bytes':len(pair_changes),'allowed':'only52-byte stub and PE checksum','code_payload':'0x5e34 <=0x8000','firmware_length':'0xaab0','length_instruction':'0x52855597'}
print('PASS independent payload maps, preserved non-target blocks, exact hooks/stubs, PE boundaries, length and checksum')
print(json.dumps(summary,indent=2))
print('LIMIT unsigned offline structure review only; no hardware execution or transparency claim')
