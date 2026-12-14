from pathlib import Path
from Registry import Registry
import hashlib,json
root=Path('C:/elish-pc');d=root/'work/tasks/bcd-local-fix-20261108';a=root/'work/runs/hive-20261108-afterboot'
def tree(k,p=''):
    result={}
    for v in k.values(): result[p+'\\'+v.name()]={'type':v.value_type(),'raw':v.raw_data().hex()}
    for s in k.subkeys():result.update(tree(s,p+'\\'+s.name()))
    return result
def read(p):return tree(Registry.Registry(str(p)).root())
x,y,z=[read(p) for p in (a/'BCD.before-bootseq',a/'BCD',d/'BCD.fixed')]
key='\\Objects\\{9dea862c-5cdd-4e70-acc1-f32b344d4795}\\Elements\\24000002\\Element'
guid='{69680f4d-d8d9-11f1-a795-000000005aad}'
expected=(guid+'\0\0').encode('utf-16le').hex()
diff=lambda u,v:[k for k in sorted(u.keys()|v.keys()) if u.get(k)!=v.get(k)]
assert y[key]['type']==1, 'REGRESSION: original defect not reproduced'
print(json.dumps({'observed_diff':[{'path':k,'before':x.get(k),'fixed':z.get(k)} for k in diff(x,z)]},indent=2))
meta='\\Description\\KeyName'
assert diff(x,z)==[meta,key], 'UNEXPECTED CHANGE AGAINST BASELINE'
assert diff(y,z)==[meta,key], 'UNEXPECTED CHANGE AGAINST BAD BCD'
assert x[meta]==y[meta]=={'type':1,'raw':('BCD00000000\0').encode('utf-16le').hex()}
assert z[meta]=={'type':1,'raw':('BCD00000001\0').encode('utf-16le').hex()}
assert [k for k in diff(x,z) if k.startswith('\\Objects\\')]==[key]
assert z[key]=={'type':7,'raw':expected},z[key]
assert any(k.startswith('\\Objects\\'+guid+'\\') for k in z),'MISSING GUID'
hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (a/'BCD.before-bootseq',a/'BCD',d/'BCD.fixed')}
assert hashes[str(a/'BCD.before-bootseq')]=='68c0e218fa7f6c3ca98d3363702ccb11da68c0bdb48fbda033ccee8f0d842840'
assert hashes[str(a/'BCD')]=='ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460'
prep=json.loads((d/'prepare-result.json').read_text(encoding='utf-8-sig'))
assert prep['success'] and prep['sha256']==hashes[str(d/'BCD.fixed')]
report={'success':True,'hashes':hashes,'difference_vs_before':diff(x,z),'difference_vs_bad':diff(y,z),'bootsequence':z[key],'source_defect_reg_sz_confirmed':True,'note':'device unknown on host is not a partition validity check; raw device elements unchanged'}
(d/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report,indent=2))
