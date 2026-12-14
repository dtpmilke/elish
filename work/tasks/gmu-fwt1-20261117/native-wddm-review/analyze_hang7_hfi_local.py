"""Local-archive-only HFI evidence; no device/KD access or inferred runtime head."""
from pathlib import Path
import argparse,hashlib,json,re,struct,collections

ROOT=Path(__file__).resolve().parents[4]
RUNS=(ROOT/'work/runs').resolve()
def analyze(prefix):
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,39}',prefix):raise ValueError('Invalid local prefix')
 result={'prefix':prefix,'atomic_snapshot':False,'runtime_gmu_head_captured':False,'inputs':{},'unavailable':[]}
 blobs={}
 for name,size in [('H',0x1c00),('hfi-q118',0x90),('hfi-q120obj',0x100),('hfi-qdata',0x3000),('gmu-log',0x4000)]:
  p=(RUNS/f'{prefix}-{name}.bin').resolve()
  if p.parent!=RUNS:raise ValueError('Archive path escaped work/runs')
  if not p.exists():result['unavailable'].append(name);continue
  b=p.read_bytes()
  if len(b)!=size:raise ValueError(f'{name}: expected{size:#x}, got{len(b):#x}')
  blobs[name]=b;result['inputs'][name]={'file':str(p),'size':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 u32=lambda b,o:struct.unpack_from('<I',b,o)[0]
 if 'H' in blobs:
  h=blobs['H'];result['H']={'timeout_counter':u32(h,0x196c),'start_counter':u32(h,0x1970),'Q':hex(struct.unpack_from('<Q',h,0x1580)[0]),'gmu_log_size':hex(u32(h,0x1a40)),'gmu_log_cpu':hex(struct.unpack_from('<Q',h,0x1a48)[0])}
 if 'hfi-q120obj' in blobs:
  b=blobs['hfi-q120obj'];result['inline_Q120_raw']=[{'offset':hex(o),'words':[hex(x) for x in struct.unpack_from('<4I',b,o)]} for o in range(0,0x100,16)]
  result['inline_object_note']='First qword is pointer S; these bytes are Q+120..220, not S records. No request ownership inferred from raw pointers.'
 pending_headers=[]
 if 'hfi-q118' in blobs and 'hfi-qdata' in blobs:
  result['queues']=[]
  for n in range(3):
   hdr=list(struct.unpack_from('<12I',blobs['hfi-q118'],n*0x30));cap=hdr[3];rd,wr=hdr[10:12]
   row={'queue':n,'header_words':[hex(x) for x in hdr],'capacity_dw':cap,'read':hex(rd),'write':hex(wr),'pending_messages':[]}
   result['queues'].append(row)
   if cap!=0x400 or not(0<=rd<cap and 0<=wr<cap):row['unavailable']='Unrecognized capacity/indices';continue
   left=(wr-rd)%cap;row['pending_dw']=left;cur=rd
   def word(i):return u32(blobs['hfi-qdata'],n*0x1000+(i%cap)*4)
   while left:
    v=word(cur);size=(v>>8)&255
    if size==0 or size>left:row['parse_warning']='Invalid/truncated packet; remainder not interpreted';break
    msg={'index':hex(cur),'size_dw':size,'id':hex(v&255),'type':hex((v>>16)&15),'sequence':hex(v>>20),'words':[hex(word(cur+i)) for i in range(size)]}
    row['pending_messages'].append(msg);pending_headers.append((n,v));left-=size;cur=(cur+size)%cap
   # Raw historical cells, not advertised as pending or necessarily packet-aligned.
   if n==1:row['preceding_12_cells']=[{'index':hex((rd-12+i)%cap),'word':hex(word(rd-12+i))} for i in range(12)]
 if 'gmu-log' in blobs:
  rows=[(i,*struct.unpack_from('<4I',blobs['gmu-log'],i*16)) for i in range(1024)]
  nonzero=[r for r in rows if any(r[1:])]
  rx=[r for r in nonzero if r[1]==0x21 and r[3]==2]
  encode=lambda r:{'slot':r[0],'type':hex(r[1]),'timestamp':hex(r[2]),'a':hex(r[3]),'b':hex(r[4])}
  result['gmu_log']={'nonzero_records':len(nonzero),'physical_nonzero_prefix':([r[0] for r in nonzero]==list(range(len(nonzero)))),'type_counts':dict(collections.Counter(hex(r[1]) for r in nonzero)),'physical_first_8':[encode(r) for r in nonzero[:8]],'physical_last_16':[encode(r) for r in nonzero[-16:]],'rx_records_in_physical_order':[encode(r) for r in rx],'boot_like_markers':[encode(r) for r in nonzero if r[1]==0x21 and r[3]==1 and r[4]==0xabababa0]}
  result['pending_header_rx_matches']=[{'queue':n,'header':hex(v),'matching_rx_slots':[r[0] for r in rx if r[4]==v]} for n,v in pending_headers]
  result['gmu_log']['ordering_note']='Physical slot order only. Exact header presence is retained-window evidence; absence does not prove nonreceipt, event loss or primary failure. Sequence reuse/epoch and torn records remain possible.'
 result['limits']=['Header, queue data, inline object, H and GMU log are sequential RAM captures, not an atomic queue transaction.','Timeout/start counters alone do not identify the primary failure or prove absent/failed ACK.','No MMIO head, new physical reads, device action or arbitrary pointer following.']
 return result

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('prefix');a=p.parse_args()
 print(json.dumps(analyze(a.prefix),indent=2))
