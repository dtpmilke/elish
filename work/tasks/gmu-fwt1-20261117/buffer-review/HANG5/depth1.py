"""Pure PM4 validation and bounded explicit-child selection. No I/O or pointer scan."""
import hashlib,struct
from ring_selector import header_ok
class Depth1Error(Exception):pass
# Exact top-level orchestration class observed in the real HANG4 IB. Unknown
# packet semantics are deliberately unsupported for selecting new read targets.
TOP_OPS={0x10,0x13,0x19,0x1d,0x23,0x26,0x3f,0x43,0x46,0x50,0x51,0x64,0x65}

def parse_pm4(data,top=True):
    if not data or len(data)%4:raise Depth1Error('PM4 byte length is empty/unaligned')
    w=struct.unpack('<%dI'%(len(data)//4),data);i=0;packets=[]
    while i<len(w):
        h=w[i];typ=h>>28
        if typ==7:
            op=(h>>16)&127;cnt=h&0x7fff
            if not header_ok(h):raise Depth1Error(f'type7 header/parity at DWORD{i:x}')
            if top and op not in TOP_OPS:raise Depth1Error(f'unsupported top-level opcode{op:x} at DWORD{i:x}')
        elif typ==4:
            op=(h>>8)&0x7ffff;cnt=h&127;odd=lambda n:1^(n.bit_count()&1)
            if not cnt or ((h>>7)&1)!=odd(cnt) or ((h>>27)&1)!=odd(op):raise Depth1Error(f'type4 count/parity at DWORD{i:x}')
        else:raise Depth1Error(f'unsupported PM4 packet type{typ:x} at DWORD{i:x}')
        if i+1+cnt>len(w):raise Depth1Error(f'truncated PM4 packet at DWORD{i:x}')
        packets.append({'word':i,'type':typ,'opcode_or_register':op,'count':cnt,'payload':list(w[i+1:i+1+cnt])});i+=1+cnt
    return packets

def explicit_calls(packets,strict):
    calls=[];unsupported=[]
    for p in packets:
        if p['type']!=7 or p['opcode_or_register']!=0x3f:continue
        if p['count']!=3:
            if strict:raise Depth1Error(f'unsupported explicit IB payload count at DWORD{p["word"]:x}')
            unsupported.append(p);continue
        pl=p['payload'];calls.append({'parent_word':p['word'],'va':pl[0]|pl[1]<<32,'words':pl[2]})
    return calls,unsupported

def overlap(a,n,b,m):return a<b+m and b<a+n
def validate_child(va,words,parent):
    if va&3 or not 0<=va<1<<39 or not 0<words<=0x400 or va+words*4>1<<39:raise Depth1Error('child VA/count/alignment/overflow bound')
    if ((va+words*4-1)>>12)-(va>>12)+1>2:raise Depth1Error('child spans more than two pages')
    if overlap(va,words*4,parent['va'],parent['words']*4):raise Depth1Error('child cycle/overlap with parent IB range')

def plan_children(data,parent,root):
    if len(data)!=parent['words']*4:raise Depth1Error('top-level byte/count mismatch')
    # Parse ALL packets first: malformed tails cannot be hidden after the first two calls.
    packets=parse_pm4(data,True);calls,_=explicit_calls(packets,True);byva={};unique=[]
    for c in calls:
        validate_child(c['va'],c['words'],parent)
        if c['va'] in byva:
            old=byva[c['va']]
            if old['words']!=c['words']:raise Depth1Error('conflicting child lengths for one VA')
            old['occurrences'].append(c['parent_word']);continue
        item={'va':c['va'],'words':c['words'],'bytes':c['words']*4,'root':root,'occurrences':[c['parent_word']]}
        byva[c['va']]=item;unique.append(item)
    if not unique:raise Depth1Error('top-level IB has no supported explicit child calls')
    selected=[{**c,'ordinal':i+1,'status':'not_started','captured_bytes':0,'data_complete':False} for i,c in enumerate(unique[:2])]
    return {'status':'planned','depth_limit':1,'max_selected':2,'command_tree_complete':False,
            'coverage':'first two unique explicit opcode3f children only; no prefix/resource/deeper traversal',
            'other_external_work_packets_not_followed':[{'parent_word':p['word'],'opcode':p['opcode_or_register'],'count':p['count'],'followed':False} for p in packets if p['type']==7 and p['opcode_or_register']==0x50],
            'top_sha256':hashlib.sha256(data).hexdigest(),'top_packet_count':len(packets),'all_calls':calls,'unique_count':len(unique),'selected_count':len(selected),'unique_children':unique,'children':selected}

def decode_child(data):
    try:
        packets=parse_pm4(data,False);calls,unsupported=explicit_calls(packets,False)
        return {'decode_status':'parsed','packet_count':len(packets),'deeper_calls':[dict(c,depth=2,followed=False) for c in calls],'unsupported_deeper_ib_packets':unsupported}
    except Depth1Error as e:
        return {'decode_status':'malformed_or_unsupported','decode_reason':str(e),'deeper_calls':[],'deeper_parse_complete':False}

def reject_cycles(parent,plan):
    """Check only observed encoded edges; never fetch a deeper node to resolve a graph."""
    sizes={parent['va']:parent['words']};edges={parent['va']:{c['va'] for c in plan['all_calls']}}
    for c in plan['unique_children']:sizes[c['va']]=c['words']
    for child in plan['children']:
        edges.setdefault(child['va'],set())
        for c in child.get('deeper_calls',[]):
            va,n=c['va'],c['words']
            if va in sizes and sizes[va]!=n:raise Depth1Error('observed deeper reference conflicts with known IB length')
            if n>0 and va<1<<39 and overlap(va,n*4,parent['va'],parent['words']*4):raise Depth1Error('observed deeper reference overlaps parent/cycles to parent')
            edges[child['va']].add(va)
    seen=set();active=set()
    def visit(va):
        if va in active:raise Depth1Error('cycle in observed explicit IB graph')
        if va in seen:return
        active.add(va)
        for nxt in edges.get(va,set()):visit(nxt)
        active.remove(va);seen.add(va)
    visit(parent['va'])
