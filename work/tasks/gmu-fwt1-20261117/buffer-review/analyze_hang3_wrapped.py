"""Offline evidence decoder for saved HANG3 circular command ring; no transport."""
from pathlib import Path
import hashlib,struct,collections,json
import pefile
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
root=Path(__file__).resolve().parents[4];runs=root/'work/runs';tag='hang3-20261118'
h=(runs/f'{tag}-H.bin').read_bytes();data=(runs/f'{tag}-gpuring.bin').read_bytes();w=list(struct.unpack('<16384I',data));N=len(w)
rb=struct.unpack('<3Q',(runs/f'{tag}-mmu-readback.bin').read_bytes());print('HROOT',hex(struct.unpack_from('<Q',h,0x13e0)[0]),'RB',*[hex(x) for x in rb])
q=lambda p:p[0]|p[1]<<32
allowed={0x44,0x10,0x3d,0x65,0x5f,0x26,0x13,0x53,0x43,0x46,0x3e,0x55,0x56,0x3f,0x6b}
def header_ok(h):
    cnt=h&0x7fff;op=(h>>16)&127
    return h>>28==7 and not h&0x0f000000 and ((h>>15)&1)==(1^(cnt.bit_count()&1)) and ((h>>23)&1)==(1^(op.bit_count()&1))
def batch(s):
    a=(w+w)[s:];cond=a[1:7]
    if cond!=[0x28,0x80,0x28,0x80,0xffff,1]:raise ValueError('COND shape')
    hdr=a[7]
    if not header_ok(hdr) or (hdr>>16)&127!=0x10:raise ValueError('NOP body header')
    length=hdr&0x7fff
    if not 0<length<0x400:raise ValueError('body bound')
    end=8+length;i=8;pk=[];b={'offset':s,'end':(s+end)%N,'length':end,'wrap':s+end>N,'root':None,'ib':[]}
    while i<end:
        hd=a[i];op=(hd>>16)&127;cnt=hd&0x7fff
        if not header_ok(hd) or op not in allowed or i+1+cnt>end:raise ValueError('packet shape/bound/parity')
        p=a[i+1:i+1+cnt];pk.append(((s+i)%N,op,p));i+=1+cnt
        if op==0x44:raise ValueError('nested COND')
        if op==0x3d:
            if cnt!=3 or 'fence' in b:raise ValueError('start fence shape')
            b['fence']=p[2];b['start_addr']=q(p)
        if op==0x53:
            if cnt!=3 or b['root'] is not None:raise ValueError('root shape')
            b['root']=q(p);b['contextidr']=p[2]
        if op==0x3f:
            if cnt!=3:raise ValueError('IB shape')
            b['ib'].append({'va':q(p),'words':p[2]})
        if op==0x46 and cnt==4 and p[0]==0x80000004:
            if 'done' in b:raise ValueError('multiple done')
            b['done']=p[3];b['done_addr']=p[1]|p[2]<<32
        if op==0x6b and (cnt!=4 or i!=end):raise ValueError('yield not terminal')
    if pk[-1][1]!=0x6b or len(b['ib'])!=1 or b.get('fence')!=b.get('done') or b.get('start_addr')!=0x8000000000 or b.get('done_addr')!=0x8000000008:raise ValueError('batch semantics')
    b['packets']=pk;return b
valid=[];bad=[]
for s,x in enumerate(w):
    if x==0x70c48006:
        try:valid.append(batch(s))
        except (ValueError,IndexError) as e:bad.append((hex(s),str(e)))
print('CANDIDATES',len(valid),'INVALID',bad)
print('TAIL_WORDS',hex(0x3fc8),*[hex(v) for v in w[0x3fc8:0x3fd0]])
print('TAIL_NOP',hex(w[0x3fc8]),'OP',hex((w[0x3fc8]>>16)&127),'COUNT',hex(w[0x3fc8]&0x7fff),'EXACT_END',0x3fc8+1+(w[0x3fc8]&0x7fff)==N)
print('TAIL_NOP_PARITY',header_ok(w[0x3fc8]),'END_WORDS',*[hex(v) for v in w[-4:]])
fences=[b['fence'] for b in valid];print('FENCE_UNIQUE',len(set(fences))==len(fences),'SORTED_RANGE_CONTIGUOUS',sorted(fences)==list(range(min(fences),max(fences)+1)))
for b in valid:print('BATCH',hex(b['offset']),hex(b['end']),'F',hex(b['fence']),'WRAP',b['wrap'],'ROOT',hex(b['root']) if b['root'] is not None else None,'IB',b['ib'])
byoffset={b['offset']:b for b in valid};byend=collections.defaultdict(list)
for b in valid:byend[b['end']].append(b)
sel=[b for b in valid if b['fence']==0xb66];print('ACTIVE_COUNT',len(sel))
if len(sel)==1:
    cur=sel[0];chain=[cur];seen={cur['offset']}
    while True:
        prev=[b for b in byend[cur['offset']] if b['fence']+1==cur['fence'] and b['offset'] not in seen]
        if cur['offset']==0 and not prev and header_ok(w[0x3fc8]) and (w[0x3fc8]>>16)&127==0x10 and 0x3fc8+1+(w[0x3fc8]&0x7fff)==N:
            prev=[b for b in byend[0x3fc8] if b['fence']+1==cur['fence'] and b['offset'] not in seen]
            if len(prev)==1:print('WRAP_BRIDGE',hex(prev[0]['fence']),hex(prev[0]['end']),'TAIL_NOP_TO_ZERO',hex(cur['fence']))
        if len(prev)!=1:print('BACKWARD_STOP',len(prev));break
        cur=prev[0];chain.append(cur);seen.add(cur['offset'])
    chain.reverse();print('CHAIN',len(chain),*[hex(b['fence']) for b in chain]);roots=[b for b in chain if b['root'] is not None];print('LAST_ROOT',[(hex(b['fence']),hex(b['root'])) for b in roots[-4:]])
    for b in chain[-5:]:
        print('DETAIL_FENCE',hex(b['fence']))
        for i,op,p in b['packets']:print('PKT',hex(i),hex(op),*[hex(x) for x in p])
    lastroot=roots[-1] if roots else None
    if lastroot:
        print('LAST_ROOT_DETAIL',hex(lastroot['fence']))
        for i,op,p in lastroot['packets']:print('ROOTPKT',hex(i),hex(op),*[hex(x) for x in p])
    active=sel[0];nxt=byoffset.get(active['end']);print('NEXT',hex(nxt['fence']) if nxt else None)
    ib=active['ib'][0];print('ACTIVE_RANGE',hex(ib['va']),hex(ib['va']+ib['words']*4),'BYTES',hex(ib['words']*4))
    for va in range(ib['va']&~4095,(ib['va']+ib['words']*4+4095)&~4095,4096):print('WALK',hex(va),*[hex((va>>s)&511) for s in [30,21,12]],'L1ADDR',hex((rb[0]&0x0000fffffffff000)+8*((va>>30)&511)))
for lev in range(3):
    p=runs/f'{tag}-ring-hang-l{lev}.bin';b=p.read_bytes();rows=[]
    for off in range(0,len(b),40):
        ts,seq,ret,*a=struct.unpack_from('<Q8I',b,off)
        if seq or ts or ret:rows.append((seq,off//40,ts,ret,a[-1],a[:-1]))
    print('LOG',lev,len(rows),len(b),hashlib.sha256(b).hexdigest(),'ERR',dict(collections.Counter(x[4] for x in rows)))
    for seq,slot,ts,ret,err,a in sorted(rows):print('REC',lev,seq,slot,hex(ts),hex(ret),hex(err),*[hex(x) for x in a])
d=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes();assert hashlib.sha256(d).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=d);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for start,end,label in [(0x2bec1c,0x2bed04,'WAIT_TIMEOUT_CLEANUP'),(0x2bdc98,0x2bdd20,'C88_CALLER'),(0x1a998,0x1aa68,'WRAP_NOP_EMITTER'),(0x1aa68,0x1abb0,'RING_ALLOCATION_WRAP')]:
    print(label);off=pe.get_offset_from_rva(start)
    for i in cs.disasm(d[off:off+end-start],start):print(hex(i.address),i.bytes.hex(),i.mnemonic,i.op_str)
