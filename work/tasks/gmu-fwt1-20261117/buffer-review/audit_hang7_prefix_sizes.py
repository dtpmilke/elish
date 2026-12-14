"""Saved-file-only H7 audit; production folder and target are never written."""
from pathlib import Path
import sys,json,hashlib,struct
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[3];RUN=ROOT/'work/runs';TAG='hang7-20261118';W=RUN/(TAG+'-walk')
sys.path.insert(0,str(OUT/'HANG7'))
from prefix_sizes import plan_prefix,plan_sizes
from depth1 import parse_pm4
sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
    m=json.loads((W/'manifest.json').read_text());base=json.loads((OUT/'hang7-analysis.json').read_text());assert not base['missing_or_mismatched'],base['missing_or_mismatched']
    r={'tag':TAG,'status':m['status'],'pages':len(m['pages']),'calls':m['transport_calls'],'verified_target_bytes':[],'findings':[],'completion_inferred':False}
    pages={p['pa']:(W/f"page-{p['pa']:x}.bin").read_bytes() for p in m['pages']};root=m['derived']['root'];parent=m['derived']['active']['ib'][0];top=(W/'active-ib.bin').read_bytes()
    def translate(va):
        table=root;trace=[]
        for level,shift in [(1,30),(2,21),(3,12)]:
            if table not in pages:return None,trace,{'missing_table':table}
            index=(va>>shift)&511;e=struct.unpack_from('<Q',pages[table],index*8)[0];trace.append({'level':level,'table':table,'index':index,'entry':e})
            if not e&1:return None,trace,{'invalid_descriptor':e}
            addr=e&0x0000fffffffff000
            if level<3 and e&2:table=addr;continue
            pa=addr+(va&((1<<shift)-1));return pa,trace,{}
        raise ValueError('unterminated')
    targets=m.get('prefix_sizes',{}).get('targets',[])
    if not targets:r['findings'].append('no saved targets')
    for t in targets:
        item=dict(t);r['verified_target_bytes'].append(item)
        if not t.get('data_complete'):continue
        data=(W/t['file']).read_bytes();assert len(data)==t['bytes'] and sha(data)==t['sha256']
        va=t['va'];left=t['bytes'];joined=bytearray();traces=[]
        while left:
            pa,trace,err=translate(va);assert pa is not None,err;assert pa&~4095 in pages;count=min(left,4096-(pa&4095));joined+=pages[pa&~4095][pa&4095:(pa&4095)+count];va+=count;left-=count;traces.append(trace)
        assert bytes(joined)==data;item.update(page_bytes_match=True,mapping_traces=traces)
        if t['kind']=='prefix':
            predicted=plan_prefix(top,parent,root)['targets'][0]
            for k in ['va','bytes','bins','slot_words','body_words','source_word']:assert t[k]==predicted[k],k
            sizeplan=plan_sizes(data,t,parent,root);item['independently_derived_sizes_plan']=sizeplan
            item['all_slots_fully_parsed']=len(sizeplan['sources'])==6
        elif t['kind']=='sizes':
            item['raw_hex']=[hex(x) for x in struct.unpack('<%dI'%(len(data)//4),data)];item['no_format_or_completion_inference']=True
    fault=W/'source-faultinfo.bin'
    if fault.exists():
        f=fault.read_bytes();far=struct.unpack_from('<Q',f,8)[0];r['fault_raw']={'FSR':struct.unpack_from('<I',f,0)[0],'FAR_reported':far,'FSYNR0':struct.unpack_from('<I',f,0x14)[0],'FSYNR1':struct.unpack_from('<I',f,0x18)[0],'TTBR0':struct.unpack_from('<Q',f,0x28)[0],'sha256':sha(f)}
        r['conditional_39bit_completions']=[]
        for high in range(8):
            va=(far&((1<<36)-1))+(high<<36);pa,trace,error=translate(va);r['conditional_39bit_completions'].append({'va':va,'trace':trace,'pa':pa,'error_or_missing':error})
        r['completion_candidate_limit']='Mathematical low36 completions only. No proof of where driver/hardware truncates FAR or of actual full transaction VA.'
    r['derived']=m['derived'];r['H_counters']=base.get('H_counters');r['source_RAM']=[]
    for suffix in ['memstore-rptr','ring-state','hfi-q118','hfi-qdata','hfi-meta']:
        f=RUN/f'{TAG}-{suffix}.bin'
        if f.exists():b=f.read_bytes();r['source_RAM'].append({'file':f.name,'bytes':len(b),'sha256':sha(b)})
    (OUT/'hang7-prefix-sizes-analysis.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
