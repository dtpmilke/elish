"""Offline saved HANG6 control bytes and source RAM proof; no target interface."""
from pathlib import Path
import json,struct,hashlib,sys
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[3];TAG='hang6-20261118';RUN=ROOT/'work/runs';W=RUN/(TAG+'-walk')
sys.path.insert(0,str(OUT/'HANG6'))
from depth1 import parse_pm4
sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
    m=json.loads((W/'manifest.json').read_text());r={'status':m['status'],'controls':m.get('controls'),'targets':[],'source_RAM':[]}
    for t in m.get('controls',{}).get('targets',[]):
        d=dict(t);d['verified']=False
        if t.get('data_complete'):
            b=(W/t['file']).read_bytes();d['verified']=len(b)==t['bytes'] and sha(b)==t['sha256'];assert d['verified']
            if t['kind']=='wait':
                v=struct.unpack('<I',b)[0];signed=lambda x:x-(1<<32) if x>>31 else x
                delta=(v-t['reference'])&0xffffffff
                d.update(raw_hex=hex(v),raw_signed=signed(v),reference_signed=signed(t['reference']),XML_documented_signed_word_comparison=signed(v)>=signed(t['reference']),actual_SQE_delta_hex=hex(delta),actual_SQE_exit_condition=delta<0x80000000,execution_position_proven=False)
            else:
                slots=[];size=t['slot_words']*4
                for i in range(t['bins']):
                    p=b[i*size:(i+1)*size];s={'slot':i,'va':hex(t['va']+i*size),'sha256':sha(p),'bytes':len(p),'raw_dwords':[hex(x) for x in struct.unpack('<%dI'%(len(p)//4),p)]}
                    try:s['packets']=parse_pm4(p,False)
                    except Exception as e:s['parse_error']=str(e)
                    slots.append(s)
                d['slots_verified']=slots
        r['targets'].append(d)
    h=(W/'source-H.bin').read_bytes();q=lambda o:struct.unpack_from('<Q',h,o)[0];u=lambda o:struct.unpack_from('<I',h,o)[0]
    r['H_memstore']={'branch_H1b60':u(0x1b60),'GPU':hex(q(0x290)),'CPU':hex(q(0x298)),'RPTR_pointer':hex(q(0x19e8)),'branch0_pointer_matches':u(0x1b60)==0 and q(0x19e8)==q(0x298)+0x18}
    for name in ['memstore-rptr','ring-state']:
        f=RUN/f'{TAG}-{name}.bin'
        if f.exists():
            b=f.read_bytes();item={'name':name,'bytes':len(b),'sha256':sha(b),'dwords':[hex(x) for x in struct.unpack('<%dI'%(len(b)//4),b)]}
            if name=='memstore-rptr' and len(b)>=28:item['RPTR_shadow']=struct.unpack_from('<I',b,24)[0];item['execution_child_PC_proven']=False
            r['source_RAM'].append(item)
    (OUT/'hang6-controls-analysis.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
