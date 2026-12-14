"""Offline proof of provider event sites and correlation for the 19:34 trace."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import subprocess, struct, sys
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'a650-pep-id'))
from inspect_pep import cs,load
p,b,h=load('QCDX')
def require(value,label):
    if not value:
        raise ValueError(label)
require(h=='30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6','QCDX')
trace=root/'a650-etw1212/gpu0.etl'
require(sha256(trace.read_bytes()).hexdigest()=='cecda8ddec10f9cfbe0f831ba970e2fbcf7b4fd18a1c161729ca866f15837646','trace')
print('QCDX',h)
def refs(ts):
 for r in range(0x2000,0x355800,4):
  w=int.from_bytes(b[r:r+4],'little')
  if w&0x1f000000!=0x10000000:continue
  d=(w>>29&3)|((w>>5&0x7ffff)<<2)
  if d>=1<<20:d-=1<<21
  if w>>31:
   page=(r&~4095)+(d<<12)
   if page!=0x195000:continue # candidate search, check ADRP and ADD below
   for a in range(r+4,r+84,4):
    v=int.from_bytes(b[a:a+4],'little')
    if v&0xffc00000==0x91000000 and (v>>5&31)==w&31 and page+(v>>10&4095) in ts:yield a,page+(v>>10&4095)
  elif r+d in ts:yield r,r+d

sites={0x195200:(1000,[0x2aaf64,0x2ab15c]),0x195930:(1001,[0xfce8]),
       0x1959e0:(1002,[0x2ab434]),0x1954f0:(1003,[0x2ab7bc]),
       0x1953a0:(1701,[0x292b34]),0x195a60:(1703,[0x292c74])}
pairs=set(refs(sites))
for desc,(num,locations) in sites.items():
    require(struct.unpack_from('<H',b,desc)[0]==num,'descriptor')
    require({a for a,t in pairs if t==desc}==set(locations),'xref')
    print('ID',num,'descriptor',hex(desc),'references',*[hex(a) for a in locations])
p.parse_data_directories(directories=[1])
imports={i.address-p.OPTIONAL_HEADER.ImageBase:i.name for d in p.DIRECTORY_ENTRY_IMPORT for i in d.imports}
for key,name in [(0x14a150,b'KeWaitForMultipleObjects'),(0x14a348,b'MmUnmapLockedPages'),(0x14a350,b'MmFreePagesFromMdl')]:
    require(imports[key]==name,'import')
    print(hex(key),name.decode())
for loc,dst in [(0x8618,0x292b00),(0x873c,0x292b00),(0x2393c,0x292c40),(0x23bdc,0x292c40),
                (0x2ab260,0xfca0),(0x2ab43c,0xe918),(0x2ab7c4,0xe918),
                (0x2941b4,0x29ba78),(0x29bc68,0x2aaff0),(0x29bd34,0x2ab5d8),
                (0x2ab6c0,0x2ab318),(0x294800,0x29cdd8),(0x29cf44,0x2ab740),(0x29cf7c,0x2ab1e8)]:
    ins=next(cs.disasm(b[loc:loc+4],loc))
    require(ins.mnemonic=='bl' and ins.op_str=='#'+hex(dst),hex(loc))
    print(hex(loc),'BL',hex(dst))
for loc in [0x8644,0x8768,0x23968,0x23c08]:
    seq=list(cs.disasm(b[loc-40:loc+4],loc-40))
    require([x.op_str for x in seq[:2]]==['x8, #0x14a000','x8, [x8, #0x150]'] and seq[-1].mnemonic=='blr','wait')
    print(hex(loc),'wait')
out=subprocess.check_output([sys.executable,'-B',str(trace.parent/'raw.py'),str(trace)],text=True)
require(out.splitlines()==(trace.parent/'raw.log').read_text().splitlines(),'raw replay')
rows=[]
for line in out.splitlines()[1:]:
    time,tid,num,*payload=line.split()
    rows.append((time,int(tid),int(num),bytes.fromhex(''.join(payload))))
require(rows[0][2]==138 and rows[-2][2]==139 and rows[-1][2]==549,'frame')
require(rows[0][3][:8]==rows[-2][3][:8] and rows[-2][3][-4:]==bytes.fromhex('010000c0'),'start status')
require(rows[-1][3][:8]==b'QCOM'+bytes.fromhex('010000c0'),'QCOM')
pool=set()
released=[]
counts=Counter()
pending=None
for time,tid,num,data in rows[1:-2]:
    if num in (1701,1703):
        require(not data and tid!=5276,'worker')
        print('worker',tid,num,time)
        continue
    if num not in (1000,1001,1002,1003):
        continue
    require(tid==5276,'startup thread')
    counts[num]+=1
    if num==1000:
        address,size,flags=struct.unpack('<QII',data)
        require((address,size) not in pool,'duplicate')
        pool.add((address,size))
    elif num==1001:
        address,size=struct.unpack('<QI',data)
        pool.remove((address,size))
        released.append((address,size))
    else:
        lo,size=struct.unpack('<II',data)
        matches=[a for a,n in pool if n==size and a&0xffffffff==lo]
        require(len(matches)==1,'ambiguous truncated address')
        address=matches[0]
    if num in (1000,1003):
        require(pending is None,'overlapping pair')
        pending=(1002 if num==1000 else 1001,address,size)
    else:
        require(pending==(num,address,size),'mismatched event pair')
        pending=None
    print(time,num,hex(address),hex(size))
require(pending is None,'incomplete pair')
require(counts=={1000:16,1002:16,1001:7,1003:7},'counts')
require(released[-1]==(0x9c000000,6400*2560),'POST')
require(set(a for a,n in released[:-1])=={0x8000000000+x for x in (0,0x1000,0x2000,0x8000,0x18000,0x22000)},'group')
print('PASS',counts,'unpaired at trace boundary',len(pool))
