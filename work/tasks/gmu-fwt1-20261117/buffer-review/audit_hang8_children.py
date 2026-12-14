"""Offline saved-H8 selection and child byte proof. Writes outside sealed H8."""
from pathlib import Path
import sys,json,struct,hashlib
sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[3];W=ROOT/'work/runs/hang8-20261118-walk'
sys.path.insert(0,str(OUT/'HANG8'))
from adjacent_children import plan_children
from depth1 import parse_pm4,Depth1Error
sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
    m=json.loads((W/'manifest.json').read_text());a=json.loads((OUT/'hang8-analysis.json').read_text());assert not a['missing_or_mismatched'],a['missing_or_mismatched']
    parent=m['derived']['active']['ib'][0];root=m['derived']['root'];top=(W/'active-ib.bin').read_bytes();saved=m.get('depth1',{})
    try:plan=plan_children(top,parent,root)
    except Depth1Error as e:
        result={'status':m['status'],'reason':m.get('reason'),'recomputed_selection_error':str(e),'saved_selection_state':saved,'physical_audit_mismatches':a['missing_or_mismatched']}
        (OUT/'hang8-children-analysis.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));return 0
    for k in ['selected_unique_indices','selection_mode','all_calls','adjacent_pair_candidates','top_sha256']:
        assert plan[k]==saved[k],k
    pages={p['pa']:(W/f"page-{p['pa']:x}.bin").read_bytes() for p in m['pages']};r={'status':m['status'],'reason':m.get('reason'),'pages':len(pages),'calls':m['transport_calls'],'plan_reproduced':True,'children':[],'derived':m['derived'],'H_counters':a.get('H_counters')}
    def lookup(va):
        table=root;trace=[]
        for level,shift in [(1,30),(2,21),(3,12)]:
            if table not in pages:return None,trace,'table_not_captured'
            ix=(va>>shift)&511;e=struct.unpack_from('<Q',pages[table],ix*8)[0];trace.append({'level':level,'table':table,'index':ix,'entry':e})
            if not e&1:return None,trace,'invalid_descriptor'
            addr=e&0x0000fffffffff000
            if level<3 and e&2:table=addr;continue
            return addr+(va&((1<<shift)-1)),trace,'leaf'
        raise ValueError('unterminated')
    for c,expected in zip(saved.get('children',[]),plan['children']):
        for k in ['va','words','root','source_unique_index','occurrences']:assert c[k]==expected[k],k
        item=dict(c);r['children'].append(item)
        if not c.get('data_complete'):continue
        b=(W/c['file']).read_bytes();assert len(b)==c['words']*4 and sha(b)==c['sha256'];va=c['va'];left=len(b);joined=bytearray();traces=[]
        while left:
            pa,trace,state=lookup(va);assert pa is not None,state;assert pa&~4095 in pages;count=min(left,4096-(pa&4095));joined+=pages[pa&~4095][pa&4095:(pa&4095)+count];va+=count;left-=count;traces.append(trace)
        assert bytes(joined)==b;item['physical_bytes_match']=True;item['traces']=traces
        try:item['full_packets']=parse_pm4(b,False)
        except Exception as e:item['parse_error']=str(e)
    f=W/'source-faultinfo.bin'
    if f.exists():
        b=f.read_bytes();far=struct.unpack_from('<Q',b,8)[0];r['actual_fault']={'FSR':struct.unpack_from('<I',b)[0],'FAR_reported':far,'FSYNR0':struct.unpack_from('<I',b,0x14)[0],'FSYNR1':struct.unpack_from('<I',b,0x18)[0],'TTBR0':struct.unpack_from('<Q',b,0x28)[0]};r['conditional_low36_completions']=[]
        for i in range(8):
            va=(far&((1<<36)-1))+(i<<36);pa,trace,state=lookup(va);r['conditional_low36_completions'].append({'va':va,'pa':pa,'trace':trace,'state':state})
        r['candidate_limit']='Only mathematical low36-to39 completions; no proof of full actual transaction address or truncation source.'
    (OUT/'hang8-children-analysis.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
