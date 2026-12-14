"""Independent post-SMMU snapshot review, no live access."""
from pathlib import Path
import struct,hashlib,json
root=Path(__file__).resolve().parents[4]
pfx=root/'work/runs/fwt4b-post-20261118'
def rd(n):
 p=Path(str(pfx)+'-'+n+'.bin');b=p.read_bytes();print('FILE',p.name,len(b),hashlib.sha256(b).hexdigest());return b
g,q,h,qs=[rd(n) for n in ('gmu-log','hfi-qdata','H','hfi-q118')]
rows=[{'slot':o//16,'type':v[0],'ts':v[1],'a':v[2],'b':v[3]} for o in range(0,len(g),16) if any(v:=struct.unpack_from('<4I',g,o))]
assert len(rows)==1024
edges=[]
for i,r in enumerate(rows):
 nxt=rows[(i+1)%len(rows)];d=(nxt['ts']-r['ts'])&0xffffffff
 edges.append({'from':r['slot'],'to':nxt['slot'],'delta':d,'raw_delta':nxt['ts']-r['ts']})
large=[e for e in edges if e['delta']>=0x80000000]
print('CYCLIC_TS_LARGE_EDGES',large)
print('EDGE_DELTA_MAX',sorted(edges,key=lambda x:x['delta'])[-5:])
if len(large)==1:
 start=large[0]['to'];order=rows[start:]+rows[:start]
 print('CHRONOLOGY_CANDIDATE oldest',start,'newest',order[-1]['slot'],'span_ticks',sum((order[i+1]['ts']-r['ts'])&0xffffffff for i,r in enumerate(order[:-1])))
else:order=rows
is_marker=lambda r:r['type']==0x21 and r['a']==0x48464934
is_rx=lambda r:r['type']==0x21 and r['a']==2
markers=[(i,r) for i,r in enumerate(order) if is_marker(r)]
rxs=[(i,r) for i,r in enumerate(order) if is_rx(r)]
print('COUNTS',len(markers),len(rxs),'MARKER_INFOS',sorted(set(r['b'] for i,r in markers)))
pairing=[]
for j,(i,r) in enumerate(markers):
 end=markers[j+1][0] if j+1<len(markers) else len(order)
 rr=[x for x in order[i+1:end] if is_rx(x)]
 pairing.append({'marker_slot':r['slot'],'rx_count_until_next_marker':len(rr),'rx_slots':[x['slot'] for x in rr],'rx_seqs':[hex(x['b']>>20) for x in rr],'adjacent_rx':bool(i+1<len(order) and is_rx(order[i+1]))})
print('PAIRING',json.dumps(pairing))
assert len(markers)==59 and len(rxs)==59
assert all(r['b']==1 for i,r in markers)
assert all(x['rx_count_until_next_marker']==1 and x['adjacent_rx'] for x in pairing)
assert all(is_rx(rows[(r['slot']+1)%1024]) for i,r in markers)
assert [r['b']>>20 for i,r in rxs]==list(range(0xfb,0x136))
assert not [r for r in order[:markers[0][0]] if is_rx(r)]
print('RX_BEFORE_FIRST_MARKER',[r for r in order[:markers[0][0]] if is_rx(r)])
print('TAIL',json.dumps(order[-30:]))
for n in range(3):
 row=struct.unpack_from('<12I',qs,0x30*n);read,write=row[10:12];print('QUEUE',n,'read',hex(read),'write',hex(write),'pending',(write-read)%0x400)
 if n==0:
  for idx in range(read,write,4):print('PENDING_Q0',hex(idx),*[f'{x:08x}' for x in struct.unpack_from('<4I',q,4*idx)])
 else:
  print('LAST_Q_WORDS',n,[(hex((write-4*j)%0x400),[f'{x:08x}' for x in struct.unpack_from('<4I',q,n*0x1000+4*((write-4*j)%0x400))]) for j in range(1,9)])
print('H_TIMEOUT_START',struct.unpack_from('<2I',h,0x196c))
q1_write=struct.unpack_from('<I',qs,0x30+0x2c)[0]
q1last=struct.unpack_from('<4I',q,0x1000+4*((q1_write-4)%0x400))
assert q1last==(0x0091031e,0x1350041e,0,0)
print('Q2_RETAINED_ASCII',repr(q[0x2008:0x2050].split(b'\0')[0]))
result={'journal_sha256':hashlib.sha256(g).hexdigest(),'marker_count':59,'rx_count':59,
 'every_marker_has_immediately_following_rx_in_next_physical_slot':True,
 'every_interval_between_markers_has_exactly_one_rx':True,'pairing':pairing,
 'timestamp_rotation_candidate':{'oldest_slot':large[0]['to'],'newest_slot':large[0]['from'],'span_ticks':sum((order[i+1]['ts']-r['ts'])&0xffffffff for i,r in enumerate(order[:-1]))},
 'producer_metadata_available':False,'chronological_order_proven':False,
 'candidate_rx_seq_range':['0xfb','0x135'],'q1_last_retained_ack_words':[hex(x) for x in q1last],
 'q0_pending_seqs':['0x136','0x137','0x138'],'q2_pending_dw':0,
 'limits':['post-SMMU manual snapshot after g/reset, not first HFI timeout','full circular journal, no producer head metadata','no independent CM3 execution signal','absent marker does not exclude stall inside logger before commit or runtime logging disable']}
(Path(__file__).resolve().parent/'fwt4b-runtime-review.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS all59 individual marker-to-adjacentRX relationships, seq range and final retainedACK verified')
