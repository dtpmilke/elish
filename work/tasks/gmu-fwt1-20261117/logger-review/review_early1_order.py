"""Bounded chronology from two saved L0 rings and post snapshot; offline only."""
from pathlib import Path
import struct,hashlib,json,re
root=Path(__file__).resolve().parents[4];run=root/'work/runs';out={}
codes={0x497:'HFI timeout',0x77c:'GMU boot timeout',0x783:'GMU boot timeout other',0xafb:'CP hang',0xadb:'CP error',0x2fb7:'fault-related',0x5ab:'SMMU',0xc88:'vote failed',0x2012:'reset timeout',0x202d:'NMI reset timeout',0xe91:'start failed'}
rawrings={}
for tag,name in [('smmu','early1-20261118-ring-flt-l0.bin'),('post','early1-post-20261118-ring-hfi-l0.bin')]:
 b=(run/name).read_bytes();assert len(b)==0x2800
 rows=[]
 for pos in range(0,len(b),40):
  w=struct.unpack_from('<10I',b,pos)
  if any(w):rows.append({'slot':pos//40,'offset':hex(pos),'time':w[0]+(w[1]<<32),'seq':w[2],'caller_low':hex(w[3]),'args':[hex(v) for v in w[4:9]],'code':hex(w[9]),'raw':list(w)})
 hits=[r for r in rows if int(r['code'],16) in codes]
 print('RING',tag,name,hashlib.sha256(b).hexdigest(),'nonzero',len(rows),'time_range',min(r['time'] for r in rows),max(r['time'] for r in rows))
 for r in hits:print('EVENT',tag,json.dumps(r))
 out[tag]={'name':name,'sha256':hashlib.sha256(b).hexdigest(),'rows_nonzero':len(rows),'events':hits}
 rawrings[tag]=rows
common=[r for r in rawrings['smmu'] if any(r['raw']==p['raw'] for p in rawrings['post'])]
assert len(rawrings['smmu'])==37 and [r['slot'] for r in rawrings['smmu']]==list(range(37))
assert len(rawrings['post'])==57 and [r['slot'] for r in rawrings['post']]==list(range(57))
assert all(a['raw']==b['raw'] for a,b in zip(rawrings['smmu'],rawrings['post']))
assert not [r for r in rawrings['smmu'] if int(r['code'],16)==0x497]
post497=[r for r in rawrings['post'] if int(r['code'],16)==0x497]
assert [r['args'][0] for r in post497]==['0xe5','0xe6','0xe7','0xe8']
assert all(int(r['caller_low'],16)-0xc43a0000==0x2bec5c for r in post497)
assert max(r['seq'] for r in rawrings['smmu'])<min(r['seq'] for r in post497)
out['identical_records_in_both']=len(common)
print('IDENTICAL_RECORDS_IN_BOTH',len(common))
f=(run/'early1-post-20261118-gmu-log.bin').read_bytes();assert len(f)==0x4000
g=[{'slot':o//16,'type':w[0],'ts':w[1],'a':w[2],'b':w[3]} for o in range(0,len(f),16) if any(w:=struct.unpack_from('<4I',f,o))]
rx=[r for r in g if r['type']==0x21 and r['a']==2]
edges=[{'from':g[i]['slot'],'to':g[(i+1)%len(g)]['slot'],'delta':(g[(i+1)%len(g)]['ts']-g[i]['ts'])&0xffffffff} for i in range(len(g))]
large=[r for r in edges if r['delta']>=2**31]
print('GMU_RECORDS',len(g),'LARGE_TS_EDGES',large)
print('GMU_RX',[(r['slot'],hex(r['b']>>20),hex(r['ts'])) for r in rx])
print('GMU_TAIL_PHYSICAL',json.dumps(g[-16:]))
if len(large)==1:
 cut=large[0]['to'];candidate=g[cut:]+g[:cut]
 candidate_rx=[r for r in candidate if r['type']==0x21 and r['a']==2]
 assert [r['b']>>20 for r in candidate_rx]==list(range(0xa7,0xe5))
 print('GMU_CANDIDATE_ORDER',cut,'to',large[0]['from'],'RXSEQ',hex(candidate_rx[0]['b']>>20),'to',hex(candidate_rx[-1]['b']>>20),'tail',json.dumps(candidate[-20:]))
out['post_gmu']={'sha256':hashlib.sha256(f).hexdigest(),'records':len(g),'large_ts_edges':large,'rx':rx,'physical_tail':g[-16:],'chronology_proven':False}
h=(run/'early1-post-20261118-H.bin').read_bytes();qs=(run/'early1-post-20261118-hfi-q118.bin').read_bytes();q=(run/'early1-post-20261118-hfi-qdata.bin').read_bytes()
out['post_counters']=list(struct.unpack_from('<2I',h,0x196c));print('H_COUNTERS',out['post_counters'])
out['post_queues']=[]
for n in range(3):
 r,w=struct.unpack_from('<2I',qs,0x30*n+0x28);row={'queue':n,'read':hex(r),'write':hex(w),'pending':(w-r)%0x400}
 if n==0:
  row['messages']=[];c=r;left=(w-r)%0x400
  while left:
   hdr=struct.unpack_from('<I',q,c*4)[0];sz=(hdr>>8)&0xff;assert 0<sz<=left
   words=[struct.unpack_from('<I',q,((c+j)%0x400)*4)[0] for j in range(sz)]
   row['messages'].append([hex(x) for x in words]);left-=sz;c=(c+sz)%0x400
 else:row['retained_previous_4dw']=[hex(x) for x in struct.unpack_from('<4I',q,n*0x1000+4*((w-4)%0x400))]
 out['post_queues'].append(row);print('QUEUE',json.dumps(row))
(Path(__file__).resolve().parent/'early1-order-review.json').write_text(json.dumps(out,indent=2)+'\n')
print('PASS 37 prefix records identical, no497 in SMMU ring, four matched caller post497, post candidateRX range')
