from pathlib import Path
import json,re,struct,hashlib
r=Path(__file__).resolve().parent
data=(r/'hfi1r6-l0.bin').read_bytes()
assert len(data)==0x2800
p=json.loads((r/'runtime.json').read_text())
base=p['module_base'] & 0xffffffff
rows=[]
for i in range(256):
    ts,seq,lr,*args=struct.unpack_from('<Q8I',data,i*40)
    if ts or seq or lr:
        rows.append(dict(slot=i,sequence=seq,timestamp=ts,rva=(lr-base)&0xffffffff,id=args[-1],args=args[:-1]))
hits=[x for x in rows if x['id']==0x497 and x['rva']==0x2bec5c]
out=dict(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),records=rows,matched=hits)
(r/'l0-analysis.json').write_text(json.dumps(out,indent=2))
print('records',len(rows),'matches',hits,'sequence bounds',min((x['sequence'] for x in rows),default=None),max((x['sequence'] for x in rows),default=None))
print('IDs',[hex(x['id']) for x in rows][:100])


