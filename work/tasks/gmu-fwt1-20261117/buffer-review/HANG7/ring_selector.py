"""Pure bounded KMD ring selector; no transport or filesystem operations.
Chronology is physical adjacency + consecutive fence, with a proven tail-NOP bridge.
Sorting is inventory only and never supplies a predecessor or root.
"""
import struct
N=0x4000
class SelectionError(Exception):
    def __init__(self,reason,audit):super().__init__(reason);self.audit=audit
def header_ok(h):
    cnt=h&0x7fff;op=(h>>16)&127
    return h>>28==7 and not h&0x0f000000 and ((h>>15)&1)==(1^(cnt.bit_count()&1)) and ((h>>23)&1)==(1^(op.bit_count()&1))
def q(p):return p[0]|p[1]<<32
def initial_prefix(w,rbva,reg):
    # Exact startup envelope and three width-specific readbacks; ME_INIT payload's
    # final driver word is deliberately not assumed initialized.
    fixed={0:0x70c8000b,12:0x70df0001,13:0,14:0x70268000,15:0x703e8003,
           16:reg,17:rbva&0xffffffff,18:rbva>>32,19:0x703e8003,20:reg+2,
           21:(rbva+8)&0xffffffff,22:(rbva+8)>>32,23:0x703e8003,24:(reg&~0x40000000)+4,
           25:(rbva+16)&0xffffffff,26:(rbva+16)>>32,27:0x70df0001,28:1,
           29:0x70e60001,30:0,31:0x70268000,32:0x70108000,33:0x70108003}
    return all(w[k]==v for k,v in fixed.items())
COMMON=[(0x3d,3),(0x65,1),(0x55,3),(0x56,15),(0x65,1),(0x3f,3),(0x65,1),(0x46,1),(0x46,4),(0x46,4),(0x46,1),(0x46,1),(0x46,4),(0x46,1),(0x55,3),(0x65,1),(0x10,3),(0x6b,4)]
ROOT_BLOCK=[(0x5f,1),(0x26,0),(0x13,0),(0x53,3),(0x13,0),(0x26,0),(0x43,3),(0x46,1),(0x3e,3),(0x5f,1)]

def candidate(w,s,rbva,reg):
    def bad(msg):raise ValueError(msg)
    if s+8>N:bad('partial COND envelope at physical EOF')
    if w[s+1:s+7]!=[0x28,0x80,0x28,0x80,0xffff,1]:bad('COND payload differs')
    hd=w[s+7]
    if not header_ok(hd) or (hd>>16)&127!=0x10:bad('invalid body NOP header/parity')
    length=hd&0x7fff;end=s+8+length
    if not 0<length<0x400 or end>N:bad('partial/oversize body crosses physical EOF')
    packets=[];i=s+8
    while i<end:
        hd=w[i];op=(hd>>16)&127;cnt=hd&0x7fff
        if not header_ok(hd) or i+1+cnt>end:bad('packet header/parity/body boundary')
        packets.append((i,op,w[i+1:i+1+cnt]));i+=1+cnt
    shape=[(op,len(p)) for _,op,p in packets];rootshape=COMMON[:2]+ROOT_BLOCK+COMMON[2:]
    if shape not in (COMMON,rootshape):bad('unsupported KMD packet layout/opcode/count/YIELD')
    p=[x[2] for x in packets];hasroot=shape==rootshape
    # Normalize optional root block, then validate every fixed semantic payload.
    if hasroot:
        r=p[2:12]
        if r[0]!=[0] or r[4]!=[] or r[6]!=[0x40000,0,0] or r[7]!=[0x31] or r[9]!=[1]:bad('root synchronization payload differs')
        if r[8]!=[reg,rbva&0xffffffff,rbva>>32]:bad('root readback control/destination differs')
        root=q(r[3]);context=r[3][2];readback_at=packets[10][0]
        if not root or root&0xfff or context!=0:bad('unsupported TABLE_UPDATE root/context')
        c=p[:2]+p[12:]
    else:root=None;context=None;readback_at=None;c=p
    fence=c[0][2]
    if c[0][:2]!=[0,0x80] or c[1]!=[0x101]:bad('start fence/marker differs')
    if c[4]!=[0xd] or c[6]!=[0xe] or c[7]!=[0x26] or c[10]!=[0x18] or c[11]!=[0x19] or c[13]!=[0x31] or c[15]!=[0x100] or c[17]!=[0,0,0,0]:bad('fixed KMD marker/event/YIELD payload differs')
    if c[8]!=[0x1c,0x30,0x80,fence] or c[9]!=[0x1d,0x30,0x80,fence] or c[12]!=[0x80000004,8,0x80,fence]:bad('completion/fence payload differs')
    if c[2][2]!=0x30000a or c[14][2]!=0x300006:bad('amble descriptor differs')
    ib={'va':q(c[5]),'words':c[5][2]}
    if not 0<ib['words']<=0x800 or ib['va']&3 or ib['va']+4*ib['words']>1<<39:bad('IB range outside bounded 39bit shape')
    return {'offset':s,'end':end,'length':end-s,'fence':fence,'done':fence,'fence_addr':0x8000000000,'done_addr':0x8000000008,'root':root,'contextidr':context,'readback_offset':readback_at,'ib':[ib]}

def select(data,start,done,rbva=0x8000022000,reg=0x4002a008):
    audit={'valid':[],'invalid_candidates':[],'verified_edges':[],'chronology':'physical adjacency + fence predecessor; numeric sorting inventory only'}
    def fail(reason):raise SelectionError(reason,audit)
    if len(data)!=N*4:fail('ring size differs from 64KiB')
    if not 0<=done<start<=0xffffffff or start!=done+1:fail('fence wrap/inconsistent executing-completed pair')
    w=list(struct.unpack('<16384I',data));valid=[]
    for s,h in enumerate(w):
        if h!=0x70c48006:continue
        # Conservative raw hint remains useful even if later body/header is corrupt.
        hint=w[s+11] if s+12<=N and w[s+1:s+7]==[0x28,0x80,0x28,0x80,0xffff,1] else None
        try:valid.append(candidate(w,s,rbva,reg))
        except ValueError as e:audit['invalid_candidates'].append({'offset':s,'fence_hint':hint,'reason':str(e)})
    audit['valid']=sorted(valid,key=lambda b:b['fence'])
    if any(x['fence_hint'] in (start,done) for x in audit['invalid_candidates']):fail('unsupported/partial/ambiguous active or previous candidate')
    if not valid:fail('no valid KMD batches')
    fs=[b['fence'] for b in valid]
    if len(set(fs))!=len(fs):fail('duplicate valid fence candidates')
    if max(fs)-min(fs)>=1<<31:fail('inventory spans possible 32bit fence wrap/mixed epochs')
    byf={b['fence']:b for b in valid};active=byf.get(start);previous=byf.get(done)
    if not active or not previous:fail('active/previous fence absent from valid inventory')
    # Reject overlapping fully valid ranges; partial candidates stay diagnostic only.
    physical=sorted(valid,key=lambda b:b['offset'])
    if any(a['end']>b['offset'] for a,b in zip(physical,physical[1:])):fail('overlapping valid KMD candidates')
    initial=initial_prefix(w,rbva,reg) and physical[0]['offset']==0x25
    tail=[]
    for i,h in enumerate(w):
        if not header_ok(h) or (h>>16)&127!=0x10 or i+1+(h&0x7fff)!=N or (h&0x7fff)<2:continue
        if any(not (b['end']<=i or b['offset']>=N) for b in valid):continue
        if w[-2:]!=[0xf1e2d3c4,i]:continue
        tail.append(i)
    audit['layout']='initial' if initial else 'wrapped';audit['tail_nop_candidates']=tail
    if not initial and len(tail)!=1:fail('wrapped ring lacks unique verified NOP-to-end outside valid batches')
    tail_start=tail[0] if len(tail)==1 else None
    def predecessor(cur):
        prev=byf.get(cur['fence']-1)
        if not prev:raise ValueError('needed predecessor fence missing')
        if prev['end']==cur['offset']:kind='adjacent'
        elif cur['offset']==0 and tail_start is not None and prev['end']==tail_start:kind='verified_tail_NOP_bridge'
        else:raise ValueError('needed predecessor not physically adjacent / unsupported padding')
        edge={'from_fence':prev['fence'],'to_fence':cur['fence'],'from_end':prev['end'],'to_start':cur['offset'],'kind':kind}
        if edge not in audit['verified_edges']:audit['verified_edges'].append(edge)
        return prev
    try:
        if predecessor(active)['fence']!=done:fail('active predecessor is not completed fence')
        cur=active;chain=[cur];seen={cur['offset']}
        while cur['root'] is None:
            cur=predecessor(cur)
            if cur['offset'] in seen:raise ValueError('cyclic predecessor chain')
            chain.append(cur);seen.add(cur['offset'])
            if len(chain)>len(valid):raise ValueError('predecessor bound exceeded')
    except ValueError as e:fail(str(e))
    root_batch=cur;chain.reverse()
    if chain[0]['fence']==start:chain=[previous]+chain
    prevroot=None;prevroot_reason=None
    try:
        cur=previous;count=0
        while cur['root'] is None:
            cur=predecessor(cur);count+=1
            if count>len(valid):raise ValueError('previous-root bound exceeded')
        prevroot=cur['root']&0x0000fffffffff000
    except ValueError as e:prevroot_reason=str(e)
    audit['needed_chain']=[b['fence'] for b in chain];audit['root_fence']=root_batch['fence'];audit['previous_root_limit']=prevroot_reason
    return {'active':active,'previous':previous,'root_batch':root_batch,'root':root_batch['root'],'previous_root':prevroot,'audit':audit}
