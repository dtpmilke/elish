"""Read-only build of an EL PIL test profile. Never edits a registry key."""
from pathlib import Path
import hashlib,struct,json,runpy
HERE=Path(__file__).resolve().parent
BASE=Path(r'C:\elish-pc\work')
s=json.loads((HERE/'el-live-pil.json').read_text())
assert (s['target'],s['arch'],s['build'])==('EL','ARM64','26300.10248')
e=runpy.run_path(str(BASE/'tasks/a650-v07/uefi-power/check.py'))
assert e['SHA256']==s['image_sha256']
_,fv=e['images']()
reserves=[(n,a,l) for _,m in e['maps'](fv) for n,a,l in m if n=='PIL Reserved']
assert len(reserves)==2 and all((a,l)==tuple(s['pil_reserved']) for _,a,l in reserves)
def mem_ranges(value):
    data=bytes.fromhex(value)
    assert struct.unpack_from('<I',data)[0]==1
    n=struct.unpack_from('<I',data,16)[0]
    assert len(data)==20+n*20
    rows=[]
    for pos in range(20,len(data),20):
        typ,_,flags,a,field=struct.unpack_from('<BBHQI',data,pos)
        scale=0 if typ==3 else {0x200:8,0x400:16,0x800:32}[flags&0xe00] if typ==7 else None
        assert scale is not None and field>0
        rows.append((a,a+(field<<scale)))
    assert sum(1 for a,b in rows if b>0x100000000)>0
    return sorted(rows)
def overlap(x,y):return max(x[0],y[0])<min(x[1],y[1])
def interval(spec): a,n=spec;return (a,a+n)
ram=mem_ranges(s['resourcehex'])
reserve=interval(s['pil_reserved'])
before=s['tuples']
out={}
for n,p in before.items():
    a,b=interval(p)
    out[n]=[(max(a,x),min(b,y)) for x,y in ram if overlap((a,b),(x,y))]
assert {k for k,v in out.items() if v}=={'PGCM','IPA','SLPI','SPSS'}
assert not any(overlap(reserve,x) for x in ram)
# Non-installable lab profile; excluded devices must be confirmed unnecessary
# on a separate test image. No inference that these firmware modules relocate.
keep={k:before[k] for k in ('ADSP','GFXSUC','VENUS','WCNSS')}
pgcm_start=before['PGCM'][0]
keep['PGCM']=[pgcm_start,reserve[1]-pgcm_start]
def verify(p):
    assert all(n and a%4096==0 and n%4096==0 for a,n in p.values())
    for a,b in map(interval,p.values()):
        assert a>=reserve[0] and b<=reserve[1] and not any(overlap((a,b),x) for x in ram)
    a,b=interval(p['PGCM'])
    x,y=interval(p['ADSP'])
    assert a<=x<y<=b
    names=list(p.keys()-{'PGCM'})
    for i,k in enumerate(names):
        assert not any(overlap(interval(p[k]),interval(p[j])) for j in names[:i])
verify(keep)
for name in ('IPA','SLPI','SPSS','PGCM'):
    invalid={**keep,name:before[name]}
    try:verify(invalid)
    except AssertionError:pass
    else:raise AssertionError(f'old {name} accepted')
report={
  'installable':False, 'scope':'isolated test-image candidate; no device modified',
  'source':{'target':s['target'],'build':s['build'],'time':s['local_time'],'image':s['image_sha256']},
  'snapshot_sha256':hashlib.sha256((HERE/'el-live-pil.json').read_bytes()).hexdigest(),
  'firmware_reserved_range':reserve,'current_RAM_conflicts':out,
  'candidate_tuples':keep,'rollback_exact_tuples':before,'rollback_empty':s['empty'],
  'isolated_image_exclusions_review':['IPA','SLPI','SPSS','CDSP','MBA'],
  'deployment_gates':['verify PEP owner','check IPA/SLPI/SPSS/CDSP/MBA not required by test profile',
    'verify PIL initializes and actually maps GFXSUC','verify ZAP LOAD and AUTH',
    'check playback, Wi-Fi, USB and real GPU draw; rollback on first failure'],
}
(HERE/'el-pil-candidate.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii')
for n in ('PGCM','IPA','SLPI','SPSS'):
    print(n,hex(sum(y-x for x,y in out[n])),'bytes overlapping live Windows RAM')
print('PASS: candidate preserves exact ADSP/GFXSUC/VENUS/WCNSS tuples, stays inside E190 reservation; four old conflicts rejected')

