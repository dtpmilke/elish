"""Offline topology audit. No binary or firmware modification."""
import hashlib,struct,runpy,contextlib,io,json,collections,sys
from pathlib import Path
import pefile
here=Path(__file__).resolve().parent
root=here.parents[2]
ref=here.parent/'gpu0-trial-20261213'
if not __debug__ or len(sys.argv)!=1: raise RuntimeError('normal interpreter and no arguments required')
with contextlib.redirect_stdout(io.StringIO()) as verify:
    fit=runpy.run_path(str(ref/'icb-kona-profile/verify-profile.py'))
    kd=runpy.run_path(str(ref/'kd-icb/verify-live.py'))
(here/'evidence.log').write_text(verify.getvalue(),encoding='utf8')
assert kd['d']==fit['page']
live=dict(kd['live'])
groups=collections.defaultdict(set)
for name in (here/'files.txt').read_text(encoding='utf-8-sig').splitlines():
    p=root/name
    assert p.resolve()==p and 'secrets' not in p.parts and p.is_relative_to(root)
    for part in [p,*p.parents]:
        if part==root:break
        if part.stat(follow_symlinks=False).st_file_attributes & 1024:raise ValueError('reparse point')
    groups[hashlib.sha256(p.read_bytes()).hexdigest()].add(name)
base='167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648'
trial='5cc241139149c3d51415017b4e0d99bb09471dd0ca1b1e9779a74505362a701f'
stock='39fafcd60536c7d36dd95187dc9f51bfc4af661b614bce4a5e9ec0729fe24e01'
def read(data):
    pe=pefile.PE(data=data,fast_load=True)
    if pe.FILE_HEADER.Machine!=0xaa64: raise ValueError('not ARM64')
    mem=pe.get_memory_mapped_image()
    def val(i,fmt='<I'):
        if i<0 or i+struct.calcsize(fmt)>len(mem):raise ValueError('bounds')
        return struct.unpack_from(fmt,mem,i)[0]
    def ptr(i):
        v=val(i,'<Q')-pe.OPTIONAL_HEADER.ImageBase
        if v<=0 or v>=len(mem):raise ValueError('pointer outside known layout')
        return v
    def string(i):
        name,term,_=mem[i:i+96].partition(b'\0')
        if not term or not name:raise ValueError('invalid name')
        return name.decode('ascii')
    info=ptr(0x1c5bc8)
    if val(info+8)!=2:raise ValueError('layout')
    node=ptr(ptr(info+0x10))
    count=val(node+0x48)
    if count!=25:raise ValueError('unexpected group count')
    vec=ptr(node+0x50)
    objects=[ptr(vec+8*i) for i in range(count)]
    if len(set(objects))!=count:raise ValueError('duplicate BCM pointer')
    names=[string(ptr(obj)) for obj in objects]
    members=[set() for obj in objects]
    for role,off,num,arr,sz in [('mas-',0x30,0x28,0xd8,0xd0),('slv-',0x40,0x38,0x98,0x90)]:
        table=ptr(node+off)
        if not 0<val(node+num)<512:raise ValueError('node count')
        for j in range(val(node+num)):
            n=ptr(table+8*j)
            label=role+string(ptr(n)).replace('_','-')
            if val(n+sz)>count:raise ValueError('invalid membership count')
            for i in range(val(n+sz)):
                idx=objects.index(ptr(ptr(n+arr)+8*i))
                members[idx].add(label)
    return names,members,hex(val(0x1c5bf8,'<Q'))
def assess(names,members,gem):
    differences={}
    for i,(name,group) in enumerate(zip(names,members,strict=True)):
        actual=fit['amap'].get(name,set())
        if not actual or actual!=group:
            differences[str(i)]={'name':name,'only_windows':sorted(group-actual),'only_dts':sorted(actual-group),
                                 'no_dts_members':not actual}
    return dict(missing=sorted(set(names)-live.keys()),duplicate=sorted(k for k,v in collections.Counter(names).items() if v>1),
                gem=gem,gem_match=gem=='0x9100000',membership_differences=differences)
out={}
for digest,paths in groups.items():
    entry={'copies':sorted(paths)}
    data=(root/min(paths)).read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest
    try:
        names,members,gem=read(data)
        entry.update(names=names,members=[sorted(g) for g in members],**assess(names,members,gem))
    except (ValueError,pefile.PEFormatError) as e:entry['unknown']=str(e)
    out[digest]=entry
(here/'matrix.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
assert out[base]['names']==fit['a']==out[stock]['names']
assert out[base]['missing']==['SN14','SN15']
assert all(set(g)==fit['wmap'][k] for g,k in zip(out[base]['members'],out[base]['names']))
print('FILES',sum(map(len,groups.values())),'UNIQUE',len(groups))
key=lambda v:(tuple(v['missing']),tuple(v['duplicate']),v['gem'],len(v['membership_differences']))
print('UNKNOWN',[(k[:12],v['unknown']) for k,v in out.items() if 'unknown' in v])
for profile,count in collections.Counter(key(v) for v in out.values() if 'unknown' not in v).items():
    print('HASHES',count,'missing, duplicate, GEM, differing or unconfirmed groups:',profile)
print('CONTROL',trial in out)
if trial in out and 'unknown' not in out[trial]:
    print('CONTROL changes',[(a,b) for a,b in zip(out[base]['names'],out[trial]['names']) if a!=b])
    print('CONTROL unchanged membership',out[base]['members']==out[trial]['members'])
    print('CONTROL differing groups',[(x['name'],len(x['only_windows']),len(x['only_dts'])) for x in out[trial]['membership_differences'].values()])
for name in ['SN11','SN14','SN15','CN0','MC0','ACV','SH0']:
    g=fit['wmap'][name]
    print(name,'exact DTS sets',sorted(k for k,v in fit['amap'].items() if g and g==v))
print('FULL EVIDENCE MATCH',sum('unknown' not in v and key(v)==((),(),'0x9100000',0) for v in out.values()))
print('Static evidence only. Name equality cannot establish hardware ownership.')
assert trial in out
with contextlib.redirect_stdout(io.StringIO()) as log:
    guard=runpy.run_path(str(here.parent/'a650-icb-match/guard.py'))
(here/'control.log').write_text(log.getvalue(),encoding='utf8')
cmd=struct.unpack('<160I',guard['data'](guard['q0'],640))
assert cmd[:6]==(0xa003,11,4,3,1,1)
addr={a:k for k,a in live.items()}
assert len(addr)==len(live)
def routes(x):
    if x[2]>6 or x[3]>8 or not x[2] or not x[3]: raise ValueError('route count')
    cfg=[addr[a] for a in x[6:6+x[2]]]
    ddr=[addr[a] for a in x[24:24+x[3]]]
    if any(x[6+x[2]:12]) or any(x[24+x[3]:32]):raise ValueError('padding')
    if len(set(cfg+ddr))!=len(cfg+ddr): raise ValueError('duplicate')
    return {'gpu_config':cfg,'gpu_memory':ddr}
q=routes(cmd)
assert q=={'gpu_config':['SH5','SN11','CN0','CO3'],'gpu_memory':['MC0','SH0','ACV']}
for i,n in [(2,7),(3,9),(6,cmd[7]),(24,0x50001),(10,1)]:
    altered=list(cmd)
    altered[i]=n
    try: routes(altered)
    except (KeyError,ValueError):continue
    raise AssertionError('negative packet accepted')
print('PASS 5 malformed count/address/padding cases')
def project(v,route):
    path=fit['matrix'][route]['nodes']
    return {n:[g for g,group in zip(v['names'],v['members']) if n in group] for n in path}
results={}
for route,sent in q.items():
    desired=fit['matrix'][route]
    expected={n:sorted(k for k,nodes in fit['amap'].items() if n in nodes) for n in desired['nodes']}
    def match(v):return all(sorted(gs)==expected[n] for n,gs in project(v,route).items())
    qualified=[k for k,v in out.items() if 'unknown' not in v and match(v)]
    extra=[g for g in sent if g not in desired['resources']]
    results[route]=dict(dts=expected,reference=project(out[base],route),control=project(out[trial],route),
                        matches_on_path_only=qualified,extra=extra,packet=sent)
    print('PATH',route,'matching node labels only',len(qualified),'extra in Q0',extra)
    print('BASE',project(out[base],route))
    print('CONTROL',project(out[trial],route))
    print('DTS',expected)
    for g in extra:
        print('EXTRA',g,'Windows members',out[trial]['members'][out[trial]['names'].index(g)],'DTS',sorted(fit['amap'].get(g,())))
assert results['gpu_config']['extra']==['SH5','CO3'] and results['gpu_memory']['extra']==[]
assert q['gpu_config'][0]=='SH5' and cmd[4]==1
print('WAIT field archived',cmd[4],'first CFG group',q['gpu_config'][0], 'first native CFG group',next(iter(fit['matrix']['gpu_config']['resources'])))
print('No assumption of wait policy for reordered commands')
(here/'paths.json').write_text(json.dumps(results,indent=2),encoding='utf8')
