from pathlib import Path
from Registry import Registry
import hashlib,json,struct
D=Path(__file__).resolve().parent
fixed=D.parent/'bcd-local-fix-20261108/BCD.fixed'
def tree(k,p=''):
    r={p+'\\'+v.name():{'type':v.value_type(),'raw':v.raw_data().hex()} for v in k.values()}
    for s in k.subkeys():r.update(tree(s,p+'\\'+s.name()))
    return r
def header(p):
    b=p.read_bytes();checksum=0
    for pos in range(0,508,4):checksum^=struct.unpack_from('<I',b,pos)[0]
    if checksum==0:checksum=1
    elif checksum==0xffffffff:checksum=0xfffffffe
    return {'seq1':struct.unpack_from('<I',b,4)[0],'seq2':struct.unpack_from('<I',b,8)[0],'checksum_ok':checksum==struct.unpack_from('<I',b,508)[0]}
baseline=tree(Registry.Registry(str(fixed)).root());report=[]
key='\\Objects\\{9dea862c-5cdd-4e70-acc1-f32b344d4795}\\Elements\\24000002\\Element'
for case in ['old-logs','no-logs']:
    p=D/case/'BCD';data=tree(Registry.Registry(str(p)).root())
    diff=[{'path':k,'before':baseline.get(k),'after':data.get(k)} for k in sorted(baseline.keys()|data.keys()) if baseline.get(k)!=data.get(k)]
    assert not [v for v in diff if v['path'].startswith('\\Objects\\')],diff
    assert all(v['path']=='\\Description\\KeyName' for v in diff),diff
    assert data[key]==baseline[key]
    h=header(p);assert h['checksum_ok'] and h['seq1']==h['seq2']
    report.append({'case':case,'header':h,'value_diff':diff,'objects_unchanged':True,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
assert hashlib.sha256(fixed.read_bytes()).hexdigest()=='8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30'
r={'success':True,'cases':report,'candidate_header':header(fixed),'limitation':'Windows bcdedit open/enum only, not UEFI boot or injected dirty-hive recovery'}
(D/'verification.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
