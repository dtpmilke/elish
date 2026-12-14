"""Read saved HANG8 only; no target/transport invocation. Writes only this folder."""
from pathlib import Path
import sys,json,hashlib,struct,collections,importlib.util,re
ROOT=Path(__file__).resolve().parents[4];OUT=Path(__file__).resolve().parent;TAG='hang8-20261118';WALK=ROOT/'work/runs'/f'{TAG}-walk'
sys.dont_write_bytecode=True
sys.path.insert(0,str(OUT/'HANG8'))
import capture_ib_ram as broker
from ring_selector import header_ok
def sha(b):return hashlib.sha256(b).hexdigest()
def packet_decode(data):
    w=struct.unpack('<%dI'%(len(data)//4),data);rows=[];i=0
    while i<len(w):
        h=w[i];typ=h>>28
        if typ==7:
            op=(h>>16)&127;n=h&0x7fff
            if not header_ok(h):raise ValueError(f'bad type7 parity/header at DWORD{i:x}')
            kind='type7'
        elif typ==4:
            op=(h>>8)&0x7ffff;n=h&127;odd=lambda x:1^(x.bit_count()&1)
            if ((h>>7)&1)!=odd(n) or ((h>>27)&1)!=odd(op):raise ValueError(f'bad type4 parity at DWORD{i:x}')
            kind='type4'
        else:raise ValueError(f'unknown packet header{h:x} at DWORD{i:x}')
        if i+1+n>len(w):raise ValueError(f'truncated packet at DWORD{i:x}')
        rows.append({'word':i,'byte_offset':i*4,'kind':kind,'opcode_or_register':op,'count':n,'payload':list(w[i+1:i+1+n])});i+=1+n
    return rows
def typed_references(packets,refs):
    """Source-typed fields only; no generic pointer-looking-word scan or target I/O."""
    pm4=ROOT/'work/tasks/gmu-fwt1-20261117/native-wddm-review/resource-adreno-pm4.xml'
    assert sha(pm4.read_bytes())=='484ed0a50718b431d9cfade59c4bb7980389c529170cd5e358874212e86797bb'
    out=[];state={}
    blocks={0:'VS_TEX',1:'HS_TEX',2:'DS_TEX',3:'GS_TEX',4:'FS_TEX',5:'CS_TEX',8:'VS_SHADER',9:'HS_SHADER',10:'DS_SHADER',11:'GS_SHADER',12:'FS_SHADER',13:'CS_SHADER',14:'IBO',15:'CS_IBO'}
    for p in packets:
        op=p['opcode_or_register'];pl=p['payload']
        if p['kind']=='type4':
            touched=set()
            for k,value in enumerate(pl):
                index=op+k;state[index]=value;r=refs.regs.get(index)
                if r is not None:
                    head=r.head if r.kind=='hi' else r
                    if head.size==2 and head.type in ('address','waddress'):touched.add(head.off)
            for index in sorted(touched):
                if index not in state or index+1 not in state:continue
                r=refs.regs[index];value=state[index]|state[index+1]<<32
                out.append({'parent_word':p['word'],'kind':'XML_typed_register_address','register':index,'name':r.name,'address':value,'XML_type':r.type,'alignment':r.align,'alignment_ok':value%r.align==0 if r.align else None,'role':'shader_object_base' if '_OBJ_START' in r.name else 'typed_resource_or_state_base','evidence':'local A6XX register XML; both halves defined in this IB; raw value, no guessed flag mask'})
        elif op in (0x32,0x34,0x36) and len(pl)>=3:
            c=pl[0];st=(c>>14)&3;ss=(c>>16)&3;sb=(c>>18)&15
            row={'parent_word':p['word'],'kind':'LOAD_STATE6','state_type':st,'state_source':ss,'state_block':blocks.get(sb,str(sb)),'dst_offset':c&0x3fff,'num_unit':(c>>22)&0x3ff,'evidence':'pinned Mesa PM4 XML CP_LOAD_STATE6'}
            if ss==2:row.update(address=(pl[1]&~3)|(pl[2]<<32),role='indirect_shader_or_state_load',bytes=None)
            elif ss==0:row.update(role='inline_payload_not_external_address',inline_dwords=max(0,len(pl)-3))
            else:row.update(role='bindless_or_UBO_source_requires_descriptor_state',address=None)
            out.append(row)
        elif op==0x43:
            for k in range(0,len(pl)-2,3):
                c,lo,hi=pl[k:k+3];n=c&0xffff
                out.append({'parent_word':p['word'],'kind':'SET_DRAW_STATE','group_id':(c>>24)&31,'count':n,'address':lo|hi<<32,'bytes':n*4,'disabled':bool(c&0x60000),'load_immed':bool(c&0x80000),'binning':bool(c&0x100000),'gmem':bool(c&0x200000),'sysmem':bool(c&0x400000),'role':'conditional_state_group_reference','evidence':'pinned Mesa PM4 XML CP_SET_DRAW_STATE'})
    return out
def main():
    path=WALK/'manifest.json'
    if not path.exists():print('WAITING: no saved manifest');return 2
    man=json.loads(path.read_text(encoding='utf-8-sig'));report={'tag':TAG,'manifest_status':man.get('status'),'resume_policy':man.get('resume_policy'),'reason':man.get('reason'),'transport_calls':man.get('transport_calls'),'page_count':len(man.get('pages',[])),'missing_or_mismatched':[],'verified_pages':[],'walks':man.get('walks',[])}
    print('STATUS',report['manifest_status'],report['resume_policy'],'REASON',report['reason'],'CALLS',report['transport_calls'],'PAGES',report['page_count'])
    ep=json.loads((WALK/'source-epoch.json').read_text(encoding='utf-8-sig'));source={}
    for name,digest in ep['sha256'].items():
        p=WALK/f'source-{name}.bin'
        if not p.exists() or sha(p.read_bytes())!=digest:report['missing_or_mismatched'].append('source hash '+name)
        else:source[name]=p.read_bytes()
    report['source_epoch']=ep
    if 'H' in source:
        report['H_counters']=dict(zip(['timeout','start'],struct.unpack_from('<2I',source['H'],0x196c)))
        print('H_COUNTERS',report['H_counters'])
    transport=[];last_pfn=None
    for path in sorted(WALK.glob('transport-*.json')):
        tr=json.loads(path.read_text(encoding='utf-8-sig'));v=tr.get('response',{});cmd=tr.get('command','');st=v.get('Status',{});sender=v.get('Sender',{});full=v.get('FullOutput','');ok=v.get('AdapterStatus')=='ok' and st.get('BootId')==man['boot_id'] and st.get('EffectiveState')=='break'
        if cmd:
            ack=sender.get('Ack','');ok=ok and sender.get('ExitCode')==0 and sender.get('Consumed') and sender.get('BootId')==man['boot_id'] and sender.get('State')=='acknowledged' and len(re.findall(r'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*'+re.escape(ack)+r'\s*$',full))==1
            if ok and cmd.startswith('!pfn '):
                try:last_pfn=broker.parse_pfn(full,int(cmd.split()[1],16))
                except broker.Abort as e:
                    report.setdefault('gate_findings',[]).append({'command':cmd,'finding':str(e)});last_pfn=None
            elif ok and cmd.startswith('!dq '):
                pa=int(cmd.split()[2],16);ok=ok and last_pfn is not None and last_pfn['PFN']==pa>>12 and cmd.split()[1]=='['+last_pfn['flag']+']';captured=broker.parse_page(full,pa);fn=WALK/f'page-{pa:x}.bin';ok=ok and fn.exists() and fn.read_bytes()==captured;last_pfn=None
        transport.append({'file':path.name,'command':cmd,'ack_boot_cache_order_ok':bool(ok)});print('TRANSPORT',path.name,cmd,bool(ok))
        if not ok:report['missing_or_mismatched'].append('transport proof '+path.name)
    report['transport_audit']=transport
    if man.get('derived'):
        regtr=json.loads((WALK/'transport-002.json').read_text(encoding='utf-8-sig'))
        regs=broker.parse_regs(regtr['response']['FullOutput'],ep.get('StopKind','HANG'))
        actual=broker.derive(source['H'],source['gpuring'],source['mmu-readback'],regs,ep,source.get('memstore'),source.get('faultinfo'))
        if actual['active']!=man['derived']['active'] or actual['root']!=man['derived']['root']:report['missing_or_mismatched'].append('selector reproducibility')
        print('REPRODUCED_SELECTOR',hex(actual['active']['fence']),hex(actual['root']),actual['active']==man['derived']['active'])
    pages={}
    for p in man.get('pages',[]):
        pa=p['pa'];fn=WALK/f'page-{pa:x}.bin';pf=WALK/f"pfn-{p['PFN']:x}.txt"
        if not fn.exists() or not pf.exists():report['missing_or_mismatched'].append(str(fn)+' or '+str(pf));continue
        b=fn.read_bytes()
        if len(b)!=4096 or sha(b)!=p['sha256']:report['missing_or_mismatched'].append(str(fn)+' length/SHA');continue
        try:
            info=broker.parse_pfn(pf.read_text(errors='replace'),p['PFN'])
            if info['cache']!=p['cache'] or info['reference_count']!=p['reference_count']:raise ValueError('manifest/PFN mismatch')
        except (ValueError,broker.Abort) as e:report['missing_or_mismatched'].append(str(pf)+str(e));continue
        pages[pa]=b;report['verified_pages'].append(p);print('PAGE',hex(pa),info['cache'],info['reference_count'],sha(b))
    for walk in man.get('walks',[]):
        print('WALK',hex(walk['va']),walk.get('status'),'PA',hex(walk.get('pa',0)))
        for t in walk.get('trace',[]):
            b=pages.get(t['table']);actual=struct.unpack_from('<Q',b,t['index']*8)[0] if b else None
            print('ENTRY',t['level'],hex(t['table']),hex(t['index']),hex(t['entry']),'MATCH',actual==t['entry'])
            if actual!=t['entry']:report['missing_or_mismatched'].append('trace/table byte mismatch '+str(t))
    report['depth1']=man.get('depth1')
    ib_items=[(label,man.get(label+'_ib'),WALK/f'{label}-ib.bin') for label in ['active','previous']]
    for child in man.get('depth1',{}).get('children',[]):
        label=f"child-{child['ordinal']:02}";meta=WALK/f'{label}.json'
        if meta.exists() and json.loads(meta.read_text(encoding='utf-8-sig'))!=child:report['missing_or_mismatched'].append(label+' metadata differs from manifest')
        print('CHILD_STATUS',label,child.get('status'),child.get('data_complete'),child.get('captured_bytes'),child.get('decode_status'))
        if child.get('data_complete'):ib_items.append((label,child,WALK/child['file']))
        elif child.get('partial_file'):
            p=WALK/child['partial_file'];ok=p.exists() and sha(p.read_bytes())==child['partial_sha256'] and len(p.read_bytes())==child['captured_bytes'];print('PARTIAL',label,ok)
            if not ok:report['missing_or_mismatched'].append(label+' partial data hash/length')
    for label,item,fn in ib_items:
        if not item:continue
        if not fn.exists():report['missing_or_mismatched'].append(str(fn));continue
        b=fn.read_bytes()
        if sha(b)!=item['sha256'] or len(b)!=item['bytes'] or len(b)!=item['words']*4:report['missing_or_mismatched'].append(str(fn)+' length/SHA');continue
        report[label+'_ib']=item;print('IB',label,hex(item['va']),hex(item['words']),sha(b))
        try:
            pk=packet_decode(b);report[label+'_packets']=pk;print('PACKETS',label,len(pk),dict(collections.Counter((p['kind'],hex(p['opcode_or_register'])) for p in pk)))
            for p in pk:print('PKT',label,hex(p['word']),p['kind'],hex(p['opcode_or_register']),p['count'],*[hex(v) for v in p['payload']])
        except ValueError as e:report[label+'_decode_error']=str(e);print('DECODE_ERROR',str(e));continue
        if label=='active':
            children=[]
            for p in pk:
                if p['kind']!='type7' or p['opcode_or_register']!=0x3f or p['count']!=3:continue
                pl=p['payload'];va=pl[0]|pl[1]<<32;table=man['derived']['root'];trace=[];status='table_page_not_captured';pa=None
                for lev,shift in [(1,30),(2,21),(3,12)]:
                    buf=pages.get(table)
                    if buf is None:break
                    ix=(va>>shift)&511;entry=struct.unpack_from('<Q',buf,ix*8)[0];trace.append({'level':lev,'table':table,'index':ix,'entry':entry})
                    if not entry&1:status='invalid';break
                    base=entry&0x0000fffffffff000
                    if lev<3 and entry&2:table=base;continue
                    if lev==3 and not entry&2:status='reserved';break
                    pa=base+(va&((1<<shift)-1));status='leaf_bytes_captured' if pa&~4095 in pages else 'leaf_valid_data_page_not_captured';break
                row={'parent_word':p['word'],'va':va,'words':pl[2],'bytes':pl[2]*4,'status':status,'pa':pa,'trace':trace};children.append(row)
                print('CHILD',hex(p['word']),hex(va),hex(pl[2]),hex(pl[2]*4),status,'PA',hex(pa) if pa is not None else None,'TRACE',[(x['level'],hex(x['index']),hex(x['entry'])) for x in trace])
            report['depth1_children']=children
        # Existing decoder annotates XML-backed registers, but some opcode names are
        # explicitly memory-based guesses. Preserve that distinction in the report.
        spec=importlib.util.spec_from_file_location('legacy_ibdec',ROOT/'work/tasks/nokd-20261115/ibdec/ibdec.py');ibdec=importlib.util.module_from_spec(spec);spec.loader.exec_module(ibdec)
        sec={'kind':'IB1','gva':item['va'],'pa':next((x['pa'] for x in man.get('walks',[]) if x['va']==item['va'] and x.get('status')=='leaf'),0),'n':item['words'],'words':list(struct.unpack('<%dI'%item['words'],b)),'used':False,'order':0,'n_unknown':False,'captured':item['words'],'tag':None}
        refs=ibdec.Refs();report[label+'_typed_references']=typed_references(pk,refs)
        ctx=ibdec.Ctx(refs,'hang8',[sec])
        try:ibdec.walk_ib(ctx,sec)
        except (IndexError,KeyError,ValueError) as e:report[label+'_annotation_unsupported']=str(e)
        (OUT/f'hang8-{label}-ib-annotated.txt').write_text('\n'.join(ctx.lines)+'\n',encoding='utf-8');report[label+'_address_references']=ctx.addrs
    report['derived']=man.get('derived');(OUT/'hang8-analysis.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    for lev in range(3):
        path=ROOT/'work/runs'/f"{TAG}-ring-{'flt' if ep.get('StopKind','HANG')=='SMMU' else 'hang'}-l{lev}.bin"
        if not path.exists():continue
        b=path.read_bytes();rows=[]
        for off in range(0,len(b),40):
            ts,seq,ret,*a=struct.unpack_from('<Q8I',b,off)
            if seq or ts or ret:rows.append((seq,off//40,ts,ret,a[-1],a[:-1]))
        print('LOG',lev,'COUNT',len(rows),'ERRORS',dict(collections.Counter(x[4] for x in rows)))
        for seq,slot,ts,ret,err,a in sorted(rows):print('REC',lev,seq,slot,hex(ts),hex(ret),hex(err),*[hex(v) for v in a])
    import pefile
    from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
    driver=(ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes();assert sha(driver)=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
    pe=pefile.PE(data=driver);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
    for s,e,label in [(0x2b4e00,0x2b4e38,'EARLY_E91_FALSE_RETURN'),(0x2b6aa0,0x2b6ad8,'EARLY_20E6_FALSE_RETURN')]:
        print(label);off=pe.get_offset_from_rva(s)
        for ins in cs.disasm(driver[off:off+e-s],s):print(hex(ins.address),ins.bytes.hex(),ins.mnemonic,ins.op_str)
    print('SOURCE_COMPLETENESS',not report['missing_or_mismatched'],report['missing_or_mismatched']);return 0
if __name__=='__main__':raise SystemExit(main())
