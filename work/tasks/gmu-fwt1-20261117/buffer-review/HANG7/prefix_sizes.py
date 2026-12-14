"""Observed H6 source class: parent START_BIN prefixes, then raw BIN_SIZE DWORDs.
Pinned Mesa XML CP_SET_BIN_DATA5 defines first/second pairs only. No size semantics
or completion inference. Actual source class is count7/control10000/contiguous+4.
"""
import json,hashlib
from depth1 import parse_pm4,Depth1Error,overlap
sha=lambda b:hashlib.sha256(b).hexdigest()
def bounds(va,n):
    if va&3 or not 0<=va<1<<39 or not 0<n<=0x1000 or va+n>1<<39 or (va+n-1)//4096-va//4096+1>2:raise Depth1Error('typed range/alignment/39bit/two-page bound')
def plan_prefix(top,parent,root):
    if len(top)!=parent['words']*4:raise Depth1Error('parent source length mismatch')
    packets=parse_pm4(top,True);starts=[p for p in packets if p['type']==7 and p['opcode_or_register']==0x50]
    if len(starts)!=1:raise Depth1Error('START_BIN absent or ambiguous')
    p=starts[0]
    if p['count']!=5:raise Depth1Error('START_BIN payload count')
    bins,lo,hi,words,body=p['payload'];va=lo|hi<<32
    if (bins,words,body)!=(6,32,0):raise Depth1Error('unsupported observed START_BIN source class')
    n=bins*words*4;bounds(va,n)
    if overlap(va,n,parent['va'],len(top)):raise Depth1Error('prefix overlaps parent')
    return {'status':'planned','root':root,'top_sha256':sha(top),'command_tree_complete':False,'coverage':'parent plus six prefixes and raw contiguous BIN_SIZE values; no children or WAIT',
            'targets':[{'kind':'prefix','va':va,'bytes':n,'bins':bins,'slot_words':words,'body_words':body,'body_followed':False,'source_word':p['word'],'captured_bytes':0,'status':'not_started'}]}
def plan_sizes(data,prefix,parent,root):
    if len(data)!=prefix['bytes']:raise Depth1Error('prefix byte length mismatch')
    rows=[];size_base=None
    for i in range(prefix['bins']):
        slot=data[i*128:(i+1)*128];packets=parse_pm4(slot,False);refs=[p for p in packets if p['type']==7 and p['opcode_or_register']==0x2f]
        if len(refs)!=1:raise Depth1Error('SET_BIN_DATA5 absent or ambiguous in slot')
        p=refs[0];q=p['payload']
        if p['count']!=7 or q[0]!=0x10000:raise Depth1Error('unsupported observed SET_BIN_DATA5 source class')
        first=q[1]|q[2]<<32;size=q[3]|q[4]<<32;bounds(first,4);bounds(size,4)
        if size_base is None:size_base=size
        if size!=size_base+4*i:raise Depth1Error('BIN_SIZE addresses are not contiguous stride4')
        rows.append({'slot':i,'packet_word':p['word'],'BIN_DATA_ADDR':first,'BIN_SIZE_ADDRESS':size,'third_pair_raw':q[5:7],'third_pair_followed':False,'slot_sha256':sha(slot),'packet_count':len(packets)})
    n=4*prefix['bins'];bounds(size_base,n)
    for va,sz in [(parent['va'],parent['words']*4),(prefix['va'],prefix['bytes'])]:
        if overlap(size_base,n,va,sz):raise Depth1Error('BIN_SIZE overlaps command source')
    return {'kind':'sizes','va':size_base,'bytes':n,'root':root,'prefix_sha256':sha(data),'sources':rows,'status':'not_started','captured_bytes':0,'interpretation':'raw DWORDs only; size format/completion semantics unproved'}

def capture_prefix_sizes(b,root,parent,Abort,Hold):
    state={'status':'validating_parent','targets':[]};b.man['prefix_sizes']=state
    def save(path,val):
        with path.open('x',encoding='utf-8') as f:json.dump(val,f,indent=2);f.write('\n')
    try:
        top=(b.out/'active-ib.bin').read_bytes()
        if sha(top)!=b.man['active_ib']['sha256']:raise Depth1Error('saved parent hash changed')
        state=plan_prefix(top,parent,root);b.man['prefix_sizes']=state;save(b.out/'prefix-plan.json',state)
    except Depth1Error as e:
        state.update(status='optional_aborted',reason=str(e));raise Abort('prefix parent gate: '+str(e))
    # Second target is derived ONLY after all six full slots parse successfully.
    targets=state['targets'];index=0
    while index<len(targets):
        t=targets[index];label='control-'+t['kind'];buf=bytearray();first=len(b.man['walks']);t['status']='capturing'
        try:
            va=t['va'];left=t['bytes']
            while left:
                pa=b.translate(root,va);page=b.page(pa&~4095);n=min(left,4096-(pa&4095));buf+=page[pa&4095:(pa&4095)+n];va+=n;left-=n;t['captured_bytes']=len(buf)
            with (b.out/(label+'.bin')).open('xb') as f:f.write(buf)
            t.update(status='captured',file=label+'.bin',sha256=sha(buf),data_complete=True)
            if t['kind']=='prefix':
                try:next_target=plan_sizes(buf,t,parent,root)
                except Depth1Error as e:raise Abort('prefix slot/source-class gate: '+str(e))
                targets.append(next_target);save(b.out/'sizes-plan.json',next_target)
            else:
                import struct
                t['raw_dwords']=list(struct.unpack('<%dI'%(len(buf)//4),buf));t['completion_inferred']=False
        except Abort as e:
            t.update(status='optional_aborted',reason=str(e));state.update(status='optional_aborted',reason=str(e));raise
        except Hold as e:
            t.update(status='hold',reason=str(e));state.update(status='hold',reason=str(e));raise
        except Exception as e:
            t.update(status='unexpected_error_hold',reason=str(e));state.update(status='hold',reason=str(e));raise
        finally:
            t['walk_indices']=list(range(first,len(b.man['walks'])))
            if buf and not t.get('data_complete'):
                with (b.out/(label+'-partial.bin')).open('xb') as f:f.write(buf)
                t.update(partial_file=label+'-partial.bin',partial_sha256=sha(buf))
            save(b.out/(label+'.json'),t)
        index+=1
    state['status']='completed'
