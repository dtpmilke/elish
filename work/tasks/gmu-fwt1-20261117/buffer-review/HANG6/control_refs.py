"""Typed, bounded command-dependency captures. No pointer scanning or recursion."""
import hashlib,json,struct
from depth1 import parse_pm4,Depth1Error,overlap

def digest(b):return hashlib.sha256(b).hexdigest()
def bounds(va,n):
    if va&3 or not 0<=va<1<<39 or not 0<n<=0x1000 or va+n>1<<39 or (va+n-1)//4096-va//4096+1>2:
        raise Depth1Error('control VA/length/alignment/39bit/two-page bound')

def plan_controls(top,child,parent,child_meta,root):
    if len(top)!=parent['words']*4 or len(child)!=child_meta['bytes']:raise Depth1Error('control source length mismatch')
    tp=parse_pm4(top,True);cp=parse_pm4(child,False)
    waits=[(i,p) for i,p in enumerate(cp) if p['type']==7 and p['opcode_or_register']==0x14]
    prefixes=[p for p in tp if p['type']==7 and p['opcode_or_register']==0x50]
    if len(waits)!=1 or len(prefixes)!=1:raise Depth1Error('control wait/prefix absent or ambiguous')
    i,w=waits[0];v=w['payload']
    if w['count']!=4 or v[0]!=0 or i<3:raise Depth1Error('unsupported WAIT_MEM_GTE shape')
    va=v[1]|v[2]<<32;ref=v[3]
    # This version admits only the exact observed event-tail class; no EVENT flag guessing.
    expected=[(0x46,[0x1c,v[1],v[2],(ref-1)&0xffffffff]),(0x46,[0x1d,v[1],v[2],ref]),(0x46,[0x3f])]
    for p,(op,pl) in zip(cp[i-3:i],expected):
        if p['type']!=7 or p['opcode_or_register']!=op or p['count']!=len(pl) or p['payload']!=pl:raise Depth1Error('WAIT preceding event write sequence mismatch')
    if i!=len(cp)-1:raise Depth1Error('WAIT is not final child packet')
    p=prefixes[0];q=p['payload']
    if p['count']!=5:raise Depth1Error('unsupported START_BIN shape')
    bins,lo,hi,words,body=q;n=bins*words*4
    if not 1<=bins<=8 or not 1<=words<=0x400 or bins*words>0x400:raise Depth1Error('prefix bins/words/total bound')
    pv=lo|hi<<32;bounds(va,4);bounds(pv,n)
    if overlap(va,4,pv,n):raise Depth1Error('control target ranges overlap')
    for a,size in [(va,4),(pv,n)]:
        for b,m in [(parent['va'],len(top)),(child_meta['va'],len(child))]:
            if overlap(a,size,b,m):raise Depth1Error('control target overlaps command source')
    return {'status':'planned','root':root,'top_sha256':digest(top),'child_sha256':digest(child),'max_targets':2,'targets':[
        {'kind':'wait','va':va,'bytes':4,'reference':ref,'signed_comparison':True,'source_word':w['word'],'status':'not_started','captured_bytes':0},
        {'kind':'prefix','va':pv,'bytes':n,'bins':bins,'slot_words':words,'body_words':body,'body_zero':body==0,'body_followed':False,'source_word':p['word'],'status':'not_started','captured_bytes':0}]}

def capture_controls(b,root,parent,Abort,Hold):
    """Reuse broker translate/page gates unchanged; persistence errors propagate to HOLD."""
    state={'status':'validating','targets':[]};b.man['controls']=state
    def save(path,val):
        with path.open('x',encoding='utf-8') as f:json.dump(val,f,indent=2);f.write('\n')
    try:
        top=(b.out/'active-ib.bin').read_bytes();meta=b.man['depth1']['children'][0];child=(b.out/meta['file']).read_bytes()
        if digest(top)!=b.man['active_ib']['sha256'] or digest(child)!=meta['sha256'] or meta.get('decode_status')!='parsed' or meta.get('root')!=root:raise Depth1Error('control source hash/root/decode mismatch')
        state=plan_controls(top,child,parent,meta,root);b.man['controls']=state
    except (Depth1Error,KeyError,IndexError) as e:
        state.update(status='optional_aborted',reason=str(e));raise Abort('control source/shape gate: '+str(e))
    save(b.out/'controls-plan.json',state)
    for target in state['targets']:
        buf=bytearray();target['status']='capturing';label='control-'+target['kind'];first=len(b.man['walks'])
        try:
            va=target['va'];left=target['bytes']
            while left:
                pa=b.translate(root,va);page=b.page(pa&~4095);n=min(left,4096-(pa&4095));buf+=page[pa&4095:(pa&4095)+n];va+=n;left-=n;target['captured_bytes']=len(buf)
            with (b.out/(label+'.bin')).open('xb') as f:f.write(buf)
            target.update(status='captured',file=label+'.bin',sha256=digest(buf),data_complete=True)
            if target['kind']=='wait':
                value=struct.unpack('<I',buf)[0];signed=lambda x:x-(1<<32) if x>>31 else x
                target.update(value=value,signed_value=signed(value),condition_at_capture=signed(value)>=signed(target['reference']),execution_position_proven=False)
            else:
                slots=[]
                for i in range(target['bins']):
                    raw=buf[i*target['slot_words']*4:(i+1)*target['slot_words']*4]
                    try:slots.append({'slot':i,'status':'parsed','packet_count':len(parse_pm4(raw,False)),'followed':False})
                    except Depth1Error as e:slots.append({'slot':i,'status':'malformed_or_unsupported','reason':str(e),'followed':False})
                target['slots']=slots
        except Abort as e:
            target.update(status='optional_aborted',reason=str(e));state.update(status='optional_aborted',reason=str(e));raise
        except Hold as e:
            target.update(status='hold',reason=str(e));state.update(status='hold',reason=str(e));raise
        except Exception as e:
            target.update(status='unexpected_error_hold',reason=str(e));state.update(status='hold',reason=str(e));raise
        finally:
            target['walk_indices']=list(range(first,len(b.man['walks'])))
            if buf and not target.get('data_complete'):
                with (b.out/(label+'-partial.bin')).open('xb') as f:f.write(buf)
                target.update(partial_file=label+'-partial.bin',partial_sha256=digest(buf))
            save(b.out/(label+'.json'),target)
    state['status']='completed'
