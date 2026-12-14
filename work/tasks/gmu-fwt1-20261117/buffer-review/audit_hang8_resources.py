"""Offline XML/PM4-typed references from actual saved H8 children, no new reads."""
from pathlib import Path
import json,struct
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[3];W=ROOT/'work/runs/hang8-20261118-walk'
def main():
    m=json.loads((W/'manifest.json').read_text());a=json.loads((OUT/'hang8-analysis.json').read_text());assert not a['missing_or_mismatched']
    pages={p['pa']:(W/f"page-{p['pa']:x}.bin").read_bytes() for p in m['pages']};root=m['derived']['root'];far=None
    if m.get('StopKind')=='SMMU':far=struct.unpack_from('<Q',(W/'source-faultinfo.bin').read_bytes(),8)[0]
    def lookup(va):
        table=root;trace=[]
        for level,shift in [(1,30),(2,21),(3,12)]:
            if table not in pages:return {'status':'next_table_not_captured','missing_table':table,'trace':trace}
            ix=(va>>shift)&511;e=struct.unpack_from('<Q',pages[table],8*ix)[0];trace.append({'level':level,'table':table,'index':ix,'entry':e})
            if not e&1:return {'status':'invalid_descriptor','trace':trace}
            addr=e&0x0000fffffffff000
            if level<3 and e&2:table=addr;continue
            pa=addr+(va&((1<<shift)-1));return {'status':'leaf_data_captured' if pa&~4095 in pages else 'leaf_data_not_captured','pa':pa,'trace':trace}
        raise ValueError('unterminated')
    refs=[]
    for key,items in a.items():
        if not key.startswith('child-') or not key.endswith('_typed_references'):continue
        for item in items:
            r={**item,'source':key,'followed':False}
            va=r.get('address')
            if va is None:refs.append(r);continue
            if r.get('disabled') or r.get('count')==0:
                r['mapping']={'status':'disabled_or_zero_count_not_followed'};refs.append(r);continue
            if not 0<=va<1<<39:r['mapping']={'status':'outside_39bit_raw_only'}
            elif r.get('alignment_ok') is False:r['mapping']={'status':'XML_alignment_mismatch_raw_only_no_flag_mask'}
            else:r['mapping']=lookup(va)
            if far is not None:r['same_low36_as_reported_FAR']=(va&((1<<36)-1))==(far&((1<<36)-1))
            refs.append(r)
    result={'status':m['status'],'StopKind':m.get('StopKind'),'root':root,'FAR_reported':far,'typed_references':refs,'limits':'Only actual captured-child XML/PM4 fields. No arbitrary pointer scan, historical address substitution, low-flag masking, new reads or inferred faulting resource. Low36 equality, if present, is conditional numeric evidence only.'}
    (OUT/'hang8-resources-analysis.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
