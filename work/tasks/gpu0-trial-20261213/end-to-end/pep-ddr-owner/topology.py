"""Compile captured SM8250 interconnect topology; no PEP or hardware writes."""
from pathlib import Path
from collections import deque
import contextlib,io,json,re,runpy
HERE=Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.StringIO()):
 v=runpy.run_path(str(HERE.parents[1]/'icb-kona-profile/verify-profile.py'))
a=runpy.run_path(str(HERE.parent/'a003-elish.py'))['read_db']()
names,nodes=v['names'],v['nodes']
def integer(b,k):return v['get'](b,k)
def string(b,k):
    m=re.search(r'(?m)^\t{4}'+re.escape(k)+r' = "([^"]+)";',b)
    return m[1] if m else None
domains={}
bcm={}
for m in re.finditer(r'(?ms)^\t{3}[^\s{]+\s*\{\n(.*?)^\t{3}\};',v['d']):
    b=m[1]; label=string(b,'label')
    if not label:continue
    if re.search(r'(?m)^\t{4}qcom,rsc-dev;',b):
        h,=integer(b,'phandle')
        assert h not in domains
        domains[h]=label
    if re.search(r'(?m)^\t{4}qcom,bcm-dev;',b):
        h,=integer(b,'phandle')
        r,=integer(b,'qcom,rscs')
        res=string(b,'qcom,bcm-name')
        assert h not in bcm and res in a
        bcm[h]=(label,r,res)
assert len(bcm)==36 and len(nodes)==161
assert set(domains.values())=={'apps_rsc','disp_rsc'}
def qualified(h):
    label,r,res=bcm[h]; address,unit,width,vcd,_=a[res]
    return (domains[r],res,address,unit,width,vcd)
rows={label:qualified(h) for h,(label,_,_) in bcm.items()}
assert len({(r[0],r[1]) for r in rows.values()})==len(rows)
for t in ('MC0','SH0','ACV'):
    assert rows[t][0]=='apps_rsc' and rows[t+'_DISPLAY'][0]=='disp_rsc'
    assert rows[t][1:]==rows[t+'_DISPLAY'][1:]
def route(s,e):
    q=deque([(names[s],(),frozenset())]); seen=set()
    while q:
        x,p,black=q.popleft()
        if x in black or (x,black) in seen:continue
        seen.add((x,black)); p=(*p,x)
        if x==names[e]:
            k={qualified(h) for z in p for h in nodes[z][2]}
            return {'path':[nodes[y][0] for y in p],
                    'votes':sorted(k,key=lambda r:(r[0],r[5],r[2]))}
        black=black|frozenset(nodes[x][3])
        assert all(z in nodes for z in nodes[x][1])
        q.extend((z,p,black) for z in nodes[x][1])
    raise ValueError(f'unreachable: {s} => {e}')
checks={
 'gpu_ddr':('mas-qnm-gpu','slv-ebi'),
 'gpu_cfg':('mas-qnm-gpu','slv-qhs-gpuss-cfg'),
 'cpu_ddr':('mas-chm-apps','slv-ebi'),
 'pcie_ddr':('mas-xm-pcie3-0','slv-ebi'),
 'usb_ddr':('mas-xm-usb3-0','slv-ebi'),
 'mdp_ddr':('mas-qxm-mdp0_display','slv-ebi_display'),
}
resolved={k:route(*p) for k,p in checks.items()}
def kv(k):return {(x[0],x[1]) for x in resolved[k]['votes']}
gpu=kv('gpu_ddr')
assert gpu=={('apps_rsc',r) for r in ('MC0','SH0','ACV')}
assert kv('gpu_cfg')=={('apps_rsc',r) for r in ('SN11','CN0')}
for p in ('cpu_ddr','pcie_ddr','usb_ddr'): assert gpu<=kv(p)
assert all(voter=='disp_rsc' for voter,name in kv('mdp_ddr'))
assert not gpu&kv('mdp_ddr')
# Removal of a client recomputes the demand set; it cannot retire a BCM
# held by other clients, nor clear the same resource on another voter.
peers=set.union(*(kv(p) for p in ('cpu_ddr','pcie_ddr','usb_ddr','mdp_ddr')))
assert (peers|gpu)-peers==set()
out={
 'deployable':False,
 'key_schema':['voter','cmd_db_name','address','unit','width','vcd'],
 'bcm':rows,
 'nodes':{k:{'edges':[nodes[i][0] for i in edges],
             'bcm':[qualified(i) for i in bcms],
             'blacklist':[nodes[i][0] if i in nodes else hex(i) for i in black]} for k,edges,bcms,black in nodes.values()},
 'routes':resolved,
}
(HERE/'elish-icb-topology.json').write_text(json.dumps(out,indent=2)+'\n',encoding='ascii')
print('PASS: all 161 nodes / 36 BCM descriptors resolved, six pinned paths and independent RSC identity')
print('PASS: removing GPU must retain all three shared memory BCMs for CPU/PCIe/USB; Display is a separate voter')
