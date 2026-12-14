"""Saved HANG4 resource-only audit; no broker, transport, device or KD imports."""
from pathlib import Path
import struct,json,hashlib,xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[4];O=Path(__file__).resolve().parent;W=R/'work/runs/hang4-20261118-walk'
sha=lambda b:hashlib.sha256(b).hexdigest()
man=json.loads((W/'manifest.json').read_text(encoding='utf-8-sig'))
ib=(W/'active-ib.bin').read_bytes();assert sha(ib)=='7ebc8d3bca5bd523d3f65e100f78c10a7945d14771f0150f6288a5fa0f882a18'
pages={}
for row in man['pages']:
 b=(W/f"page-{row['pa']:x}.bin").read_bytes();assert len(b)==4096 and sha(b)==row['sha256'];pages[row['pa']]=b
root=man['derived']['root'];assert root==0x19960c000
xp=R/'work/scout/refs-a650-20261109/envytools-master/registers/adreno/a6xx.xml';x=ET.parse(xp).getroot();NS={'n':'http://nouveau.freedesktop.org/'}
regs={}
for dom in x.findall('n:domain',NS):
 if dom.get('name')!='A6XX':continue
 def visit(el,base=0):
  for c in el:
   tag=c.tag.split('}')[-1]
   if tag=='array':
    for i in range(int(c.get('length','1'),0)):visit(c,base+int(c.get('offset','0'),0)+i*int(c.get('stride','1'),0))
   elif tag in ('reg32','reg64'):regs[base+int(c.get('offset'),0)]=dict(c.attrib,words=2 if tag=='reg64' else 1)
 visit(dom)

def walk(va):
 table=root;trace=[]
 for lev,shift in [(1,30),(2,21),(3,12)]:
  if table not in pages:return {'status':'table_not_captured','missing_table':table,'trace':trace}
  ix=(va>>shift)&511;e=struct.unpack_from('<Q',pages[table],ix*8)[0];trace.append({'level':lev,'table':table,'index':ix,'entry':e})
  if not e&1:return {'status':'invalid_entry','trace':trace}
  if lev<3 and e&2:table=e&0x0000fffffffff000;continue
  if lev==3 and not e&2:return {'status':'reserved_entry','trace':trace}
  pa=(e&0x0000fffffffff000)+(va&((1<<shift)-1));return {'status':'valid_leaf','pa':pa,'data_page_captured':(pa&~4095) in pages,'trace':trace}
 raise AssertionError('walk')

w=struct.unpack('<%dI'%(len(ib)//4),ib);pk=[];i=0;vals={};refs=[]
odd=lambda x:1^(x.bit_count()&1)
while i<len(w):
 h=w[i];t=h>>28
 if t==7:
  n=h&32767;op=(h>>16)&127;assert (h>>15)&1==odd(n) and (h>>23)&1==odd(op)
 elif t==4:
  n=h&127;op=(h>>8)&0x7ffff;assert (h>>7)&1==odd(n) and (h>>27)&1==odd(op)
 else:raise AssertionError((i,h))
 assert i+n<len(w);p=list(w[i+1:i+n+1]);pk.append({'dw':i,'type':t,'op':op,'payload':p})
 if t==4:
  for j,v in enumerate(p):vals[op+j]=v
  for j in range(n):
   rr=regs.get(op+j)
   if rr and rr.get('type') in ('address','waddress'):
    assert rr['words']==2 and j+1<n
    refs.append({'dw':i,'kind':'register','name':rr['name'],'register':op+j,'va':p[j]|p[j+1]<<32,'span_bytes':None,'definition':rr})
 elif op==0x3f:
  assert n==3;refs.append({'dw':i,'kind':'explicit_child','name':'CP_INDIRECT_BUFFER','va':p[0]|p[1]<<32,'span_bytes':p[2]*4,'count_dw':p[2]})
 elif op==0x46 and n==4:
  refs.append({'dw':i,'kind':'event_address_operand','name':'CP_EVENT_WRITE','event':p[0],'va':p[1]|p[2]<<32,'span_bytes':None,'payload_value':p[3]})
 elif op==0x50:
  assert n==5;refs.append({'dw':i,'kind':'bin_prefix','name':'CP_START_BIN','va':p[1]|p[2]<<32,'span_bytes':p[0]*p[3]*4,'bins':p[0],'prefix_dw':p[3],'body_dw':p[4]})
 elif op==0x43:
  assert n%3==0
  for j in range(0,n,3):refs.append({'dw':i,'kind':'draw_state','name':'CP_SET_DRAW_STATE','va':p[j+1]|p[j+2]<<32,'span_bytes':(p[j]&65535)*4,'flags':p[j]})
 i+=n+1
assert i==len(w) and len(pk)==108
for ref in refs:
 if ref['va']==0:ref['mapping']={'status':'zero_encoded_pointer_no_walk'};continue
 ref['mapping']=walk(ref['va'])
 span=ref['span_bytes']
 if span and span<=0x10000:
  ref['covered_pages']=[{'va':v,'mapping':walk(v)} for v in range(ref['va']&~4095,(ref['va']+span+4095)&~4095,4096)]
report={'root':root,'ib_sha256':sha(ib),'register_xml_path':str(xp),'register_xml_sha256':sha(xp.read_bytes()),'pm4_xml_sha256':sha((O/'resource-adreno-pm4.xml').read_bytes()),'resources':refs,'packets':pk,'vsc_pitch':vals[0xc32],'vsc_limit':vals[0xc33],'vsc_pipe_configs':[vals[0xc10+i] for i in range(32)]}
(O/'HANG4-RESOURCES.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print('ROOT',hex(root),'IB',len(ib),'SHA256',sha(ib),'PKTS',len(pk),'REGISTER_XML_SHA256',report['register_xml_sha256'],'PM4_XML_SHA256',report['pm4_xml_sha256'])
for ref in refs:
 m=ref['mapping'];print('REF',hex(ref['dw']),ref['kind'],ref['name'],hex(ref['va']),'SPAN',ref['span_bytes'],'MAP',m['status'],'PA',hex(m['pa']) if 'pa'in m else None,'MISSING_TABLE',hex(m['missing_table']) if 'missing_table'in m else None,'TRACE',[(a['level'],hex(a['index']),hex(a['entry'])) for a in m.get('trace',[])])
print('VSC_PITCH',hex(vals[0xc32]),'LIMIT',hex(vals[0xc33]),'DIFFERENCE',vals[0xc32]-vals[0xc33])
print('VSC CONFIGURED PIPE WINDOWS (potential capacities, not execution proof)')
report['vsc_potential_pipe_windows']=[]
for name,base in [('prim',0x29025b0000),('draw',0x29004d0000)]:
 for i,cfg in enumerate(report['vsc_pipe_configs']):
  width=(cfg>>20)&63;height=(cfg>>26)&63
  if not width or not height:continue
  a=base+i*report['vsc_pitch'];end=a+report['vsc_limit']-1
  row={'stream':name,'pipe':i,'start':a,'end_inclusive':end,'pitch':report['vsc_pitch'],'limit':report['vsc_limit'],'start_mapping':walk(a),'end_mapping':walk(end)}
  report['vsc_potential_pipe_windows'].append(row)
  print(name,i,hex(a),hex(end),row['start_mapping']['status'],row['end_mapping']['status'])
(O/'HANG4-RESOURCES.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')

