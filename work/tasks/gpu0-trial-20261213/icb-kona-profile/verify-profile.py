from pathlib import Path
from collections import deque
import hashlib,re,struct,sys
import pefile
r=Path(r'C:\elish-pc')
p=r/'work/dev/d3d-dispfloor/ref-live.dts'
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='c2f39056acd365a7f98dfc2ca33d3d0394a91317ef28557ecd41a32f9afd7f3e'
d=raw.decode('utf-8',errors='replace')
def get(b,k):
 m=re.search(r'(?m)^\t{4}'+re.escape(k)+r'\s*=\s*<([^>]+)>;',b)
 return tuple(int(x,0) for x in m[1].split()) if m else ()
nodes={}; names={}; bc={}
for mat in re.finditer(r'(?ms)^\t{3}[^\s{]+\s*\{\n(.*?)^\t{3}\};',d):
 b=mat[1]; h=get(b,'phandle')
 l=re.search(r'(?m)^\t{4}label = "([^"]+)";',b)
 if len(h)!=1 or not l:continue
 n=l[1]; h=h[0]
 if re.search(r'(?m)^\t{4}qcom,bcm-dev;',b):
  bc[h]=n; continue
 if not n.startswith(('mas-','slv-')) or not get(b,'cell-id'):continue
 assert h not in nodes and n not in names
 names[n]=h
 nodes[h]=(n,get(b,'qcom,connections'),get(b,'qcom,bcms'),get(b,'qcom,blacklist'))
def path(a,z):
 src,dst=names[a],names[z]
 todo=deque([(src,[],frozenset())]);seen=set()
 while todo:
  x,prev,forbid=todo.popleft()
  if x in forbid or (x,forbid) in seen:continue
  seen.add((x,forbid));prev=prev+[x]
  if x==dst:return [(nodes[q][0],[bc[j] for j in nodes[q][2]]) for q in prev]
  n,edge,b,q=nodes[x]; forbid=forbid|frozenset(q)
  todo.extend((a,prev,forbid) for a in edge if a in nodes)
 raise ValueError((a,z,'route absent'))
for a,z in [('mas-qnm-gpu','slv-qhs-gpuss-cfg'),('mas-qnm-gpu','slv-ebi'),('mas-xm-pcie3-0','slv-ebi'),('mas-xm-usb3-0','slv-ebi')]:
 route=path(a,z)
 print(a,z, ' -> '.join(n+('['+','.join(b)+']' if b else '') for n,b in route))
stock=r/'data/share/drv/kona/Drivers/SOC/PowerManagement/qcpep8250.sys'
def nameset(path,pin):
 data=path.read_bytes()
 assert hashlib.sha256(data).hexdigest()==pin
 pe=pefile.PE(data=data,fast_load=True);buf=pe.get_memory_mapped_image(); image=pe.OPTIONAL_HEADER.ImageBase
 def ptr(a):
  p=struct.unpack_from('<Q',buf,a)[0]-image
  assert 0<p<len(buf)
  return p
 def word(a):return struct.unpack_from('<I',buf,a)[0]
 def s(a):return buf[a:a+64].split(b'\0',1)[0].decode('ascii')
 info=ptr(0x1c5bc8); node=ptr(ptr(info+0x10)); vec=ptr(node+0x50)
 assert word(info+8)==2 and word(node+0x48)==25
 names=[s(ptr(ptr(vec+8*j))) for j in range(25)]
 return names,hex(struct.unpack_from('<Q',buf,0x1c5bf8)[0])
base=r/'work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/backup/qcpep8250.sys'
a,asm=nameset(base,'167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648')
b,bsm=nameset(stock,'39fafcd60536c7d36dd95187dc9f51bfc4af661b614bce4a5e9ec0729fe24e01')
print('STOCK_SAME_BCM_NAMES',a==b,'MISSING',[n for n in b if n in ('SN14','SN15')],'GEM',asm,bsm)
assert a==b and a[-2:]==['SN14','SN15']
print('BCM_IN_BOARD_DTS',len(bc),'CO3', 'CO3' in bc.values(), 'SH5','SH5' in bc.values())

from collections import defaultdict
p=pefile.PE(str(base),fast_load=True); buf=p.get_memory_mapped_image(); image=p.OPTIONAL_HEADER.ImageBase
def ptr(a):
 p=struct.unpack_from('<Q',buf,a)[0]-image
 assert 0<p<len(buf),hex(a)
 return p
def w(a):return struct.unpack_from('<I',buf,a)[0]
def s(a):return buf[a:a+64].split(b'\0',1)[0].decode('ascii')
wmap=defaultdict(set); amap=defaultdict(set)
g=ptr(ptr(ptr(0x1c5bc8)+0x10))
for role,off,count,bo,bcnt in [('mas-',0x30,0x28,0xd8,0xd0),('slv-',0x40,0x38,0x98,0x90)]:
 tbl=ptr(g+off)
 for j in range(w(g+count)):
  n=ptr(tbl+8*j); label=role+s(ptr(n)).replace('_','-')
  for i in range(w(n+bcnt)):
   ref=ptr(ptr(n+bo)+8*i)
   wmap[s(ptr(ref))].add(label)
for n,_,bs,_ in nodes.values():
 for v in bs:amap[bc[v]].add(n.replace('_','-'))
aliases={'SH2':'SH5','SH3':'SH4','SN3':'CO3','SN4':'SN3','SN8':'SN6','SN9':'SN7','SN11':'SN8','SN14':'SN12','SN15':'SN11'}
for old,new in aliases.items():
 common=sorted(wmap[old]&amap[new])
 print('MAP',old,new,'old',sorted(wmap[old]),'new',sorted(amap[new]),'common',common)
print('OLD_GPU_CFG_ENDPOINT_BCM',[k for k,v in wmap.items() if 'slv-qhs-gpuss-cfg' in v])
print('OLD_GPU_BRIDGE_BCM',[k for k,v in wmap.items() if 'mas-qnm-gemnoc' in v])

from hashlib import sha256
import json
oldinfo=r/'work/tasks/a650-profile-1212/icb-check.json'
stock_cmd=json.loads(oldinfo.read_text())['resources']
log=r/'work/tasks/gpu0-trial-20261213/kd-icb/console.log'
text=log.read_text(errors='replace')
frag=text.split('\nICBCAP_CMD_DB\n')[1].split('\nICBCAP_DONE')[0]
frame=re.findall(r'^([0-9a-f]+)\x60([0-9a-f]+)\s+([0-9a-f ]{23})-([0-9a-f ]{23})',frag,re.M|re.I)
assert len(frame)==256
page=b''.join(bytes.fromhex(a+' '+b) for _,_,a,b in frame)
assert sha256(page).hexdigest()=='e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef'
sec,=[(o,n) for i in range(8) for k,o,_,n,_ in [struct.unpack_from('<5H',page,8+16*i)] if k==5]
table={}
for i in range(sec[1]):
 nm,_,_,addr,_,_=struct.unpack_from('<8sIIIHH',page,0x90+sec[0]+24*i)
 table[nm.rstrip(b'\0').decode()]=addr
assert table=={k:int(n,16) for k,n in stock_cmd.items()}
def profile(src,dst):
 route=path(src,dst)
 picks=list(dict.fromkeys(x for _,f in route for x in f))
 assert all(x in table for x in picks)
 return {'source':src,'target':dst,'nodes':[x for x,_ in route],
         'resources':{x:hex(table[x]) for x in picks}}
matrix={key:profile(src,end) for key,src,end in [
 ('gpu_config','mas-qnm-gpu','slv-qhs-gpuss-cfg'),('gpu_memory','mas-qnm-gpu','slv-ebi'),
 ('pcie0_memory','mas-xm-pcie3-0','slv-ebi'),('usb3_pri_memory','mas-xm-usb3-0','slv-ebi')]}
def gate_gpu_path(route,pair,live):
 if route not in ('gpu_config','gpu_memory'):raise ValueError('not a GPU route')
 exp=matrix[route]
 if pair!=(exp['source'],exp['target']):raise ValueError('incorrect endpoints')
 want={k:int(v,16) for k,v in exp['resources'].items()}
 if any(live.get(k)!=v for k,v in want.items()):raise ValueError('wrong or missing resource')
 return want
gpu=('mas-qnm-gpu','slv-qhs-gpuss-cfg')
assert gate_gpu_path('gpu_config',gpu,table)=={'SN11':0x500a4,'CN0':0x50074}
cases=[('gpu_config',gpu,{**table,'SN11':table['SN12']}),
       ('gpu_config',gpu,{k:v for k,v in table.items() if k!='SN11'}),
       ('gpu_config',('mas-xm-pcie3-0','slv-ebi'),table),
       ('usb3_pri_memory',gpu,table)]
for case in cases:
 try: gate_gpu_path(*case)
 except ValueError: pass
 else: raise AssertionError('bad path admitted')
print('PASS: 4 negative GPU resource/path controls')
assert matrix['gpu_config']['resources']=={'SN11':'0x500a4','CN0':'0x50074'}
assert matrix['gpu_memory']['resources']=={'SH0':'0x50004','MC0':'0x50000','ACV':'0x5007c'}
assert 'SN12' in matrix['pcie0_memory']['resources'] and 'SN12' not in matrix['gpu_config']['resources']
assert 'SN7' in matrix['usb3_pri_memory']['resources'] and 'SN7' not in matrix['gpu_config']['resources']
def verify_graph_claim(src,dst):
 common=wmap[src]&amap[dst]
 if not common:return 'not matched'
 if wmap[src]!=amap[dst]:return 'partial'
 return 'exact nodes'
claim={a:{'target':b,'evidence':verify_graph_claim(a,b)} for a,b in aliases.items()}
assert claim['SN15']['evidence']=='exact nodes'
assert claim['SN14']['evidence']=='partial'
assert claim['SH2']['evidence']=='not matched' and claim['SN3']['evidence']=='not matched'
assert any(c['evidence']!='exact nodes' for c in claim.values())
out={'deployment_permitted':False,'scope':'offline board resource membership only; no votes or kernel ABI',
     'reference_pep_gem':bsm,'installed_pep_gem':asm,'board_gem':'0x9100000',
     'live_cmd_db_page_sha256':sha256(page).hexdigest(),'routes':matrix,'old_alias_checks':claim}
print('PASS: real board paths and live addresses, shared PCIe and USB separated, stock donor and old bulk map NOT deployable')
if len(sys.argv)==2:
 with Path(sys.argv[1]).open('x',encoding='utf-8') as f: json.dump(out,f,indent=2);f.write('\n')


