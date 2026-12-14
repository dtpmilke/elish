"""Offline only: pin archived PEP/AOP, validate the ICB hard prerequisite."""
from pathlib import Path
from collections import Counter
import hashlib, sys, struct
import pefile
here=Path(__file__).resolve().parent
tasks=here.parents[1]
sys.path.insert(0,str(tasks/'a650-pep-id'))
from inspect_pep import cs, load
p,b,h=load('qcpep')
assert h=='167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648'
aop=(tasks.parent/'dev/d3d-dispfloor/aop_a.img').read_bytes()
assert hashlib.sha256(aop).hexdigest()=='e843bb9d60fdc6f7fc67da711c6733a7ba13076c32828a5a5c729ef1bee8e12e'
db={}
for i in range(37):
 n,_,_,addr,sz,offset=struct.unpack_from('<8sIIIHH',aop,0x1e4e0+24*i)
 assert sz==8 and offset==8*i and addr>>16==5
 n=n.rstrip(b'\0').decode('ascii')
 assert n not in db
 db[n]=addr
def data(pe,buf):
 def w(r):return struct.unpack_from('<I',buf,r)[0]
 def s(r):return buf[r:r+64].split(b'\0',1)[0].decode('ascii')
 def ptr(r):
  a=struct.unpack_from('<Q',buf,r)[0]-pe.OPTIONAL_HEADER.ImageBase
  assert 0<a<len(buf)
  return a
 assert s(ptr(0x1c5bc0))=='icb_info'
 info=ptr(0x1c5bc8)
 assert w(info+8)==2 and s(ptr(ptr(info)))=='/icb/arbiter'
 groups=[]
 for i in range(2):
  g=ptr(ptr(info+16)+8*i)
  vec=ptr(g+0x50)
  groups.append([s(ptr(ptr(vec+8*j))) for j in range(w(g+0x48))])
 return groups
def ins(pc):
 i=next(cs.disasm(b[pc:pc+4],pc))
 return i.mnemonic+' '+i.op_str
def checks(table):
 for r,s in table.items():assert ins(r)==s,(hex(r),ins(r))
checks({0x1326cc:'ldr x19, [x8, w20, uxtw #3]',0x132738:'bl #0x114600',
        0x132740:'cbnz w0, #0x1324b4',0x1324b4:'mov w0, #0',
        0x11473c:'cmp x5, x8',0x114778:'b.hs #0x11462c',0x11462c:'mov w20, #1',0x114630:'mov w0, w20',
        0x12ef0c:'bl #0x132288',0x12ef14:'cbz w8, #0x12f054',
        0x12efa4:'bl #0x105ef8',0x12e570:'str x9, [x10, #0xe78]',
        0x455d0:'bl #0x103098',0x455e0:'b.ne #0x455ec',0x455e4:'mov w0, #-0x3fffffff'})
base,display=data(p,b)
assert len(base)==25 and len(display)==6
assert [n for n in base if n not in db]==['SN14','SN15']
assert all(n in db for n in display)
two={'SN14':'SN12','SN15':'SN11'}
def mapnames(names,m):return [m.get(n,n) for n in names]
def lookup(names):
 absent=[n for n in names if n not in db]
 dup={n for n,m in Counter(names).items() if m>1}
 return absent, dup
assert lookup(mapnames(base,two))==([],{'SN11'})
collision_model={**two,'SN11':'SN8','SN8':'SN6'}
assert lookup(mapnames(base,collision_model))==([],set())
old=tasks/'gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/qcpep8250-lpi-icb-names.signed.sys'
raw=old.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='12675df11d333d90c6a5ca54a48c1d5236473c8e7d339b6c0efd6076e1899e75'
pe=pefile.PE(data=raw,fast_load=True)
old_base,old_disp=data(pe,pe.get_memory_mapped_image())
assert lookup(old_base)==([],set()) and old_disp==display
assert sum(x!=y for x,y in zip(old_base,base))==9
print('pinned baseline; two groups: BCM names',len(base),len(display))
print('missing at slots',[(i,n) for i,n in enumerate(base) if n not in db])
print('lookup failure prevents /icb/arbiter definition; inputs are archival, not live')
print('two-name model duplicates SN11; four-name model only passes membership/uniqueness, NOT hardware')
print('old 9-name build passes membership/uniqueness; earlier boot hang rules out using it as a fix')

