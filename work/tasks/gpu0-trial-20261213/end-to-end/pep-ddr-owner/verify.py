from pathlib import Path
from collections import defaultdict
import hashlib,json,re,runpy
ROOT=Path(r'C:\elish-pc')
HERE=Path(__file__).resolve().parent
TRIAL=HERE.parents[1]
profile=runpy.run_path(str(TRIAL/'icb-kona-profile/verify-profile.py'))
archive=runpy.run_path(str(HERE.parent/'a003-elish.py'))
db=archive['read_db']()
def require(x,msg):
    if not x:raise ValueError(msg)
def integer(t,k):
    q=re.search(r'(?m)^\s*'+re.escape(k)+r'\s*=\s*<([^>]+)>;',t)
    require(q is not None, k)
    return tuple(int(x,0) for x in q[1].split())
d=profile['d']
gpu=d.split('\t\tqcom,kgsl-3d0@3d00000 {',1)[1].split('\n\t\t};',1)[0]
busbin=re.search(r'(?ms)^\t{4}qcom,gpu-pwrlevels-1 \{(.*?)^\t{4}\};',gpu)[1]
require(integer(busbin,'qcom,speed-bin')==(1,),'unknown GPU bin')
initial,=integer(busbin,'qcom,initial-pwrlevel')
power=re.search(r'(?ms)^\t{5}qcom,gpu-pwrlevel@'+str(initial)+r' \{(.*?)^\t{5}\};',busbin)[1]
require(integer(power,'reg')==(initial,),'bad GPU power index')
rate,=integer(power,'qcom,gpu-freq')
require(rate==305000000,'bin does not match captured Android pwrlevel')
ddr={}
for typ,table_id in ((7,0),(8,1)):
    i,=integer(power,f'qcom,bus-min-ddr{typ}')
    b=re.search(r'(?ms)^\t{3}qcom,gpu-bus-table-'+str(table_id)+r' \{(.*?)^\t{3}\};',gpu)[1]
    table=integer(b,'qcom,msm-bus,vectors-KBps')
    count,=integer(b,'qcom,msm-bus,num-cases')
    require(len(table)==4*count and 0<i<count,'bad request index')
    source,sink,avg,peak=table[i*4:i*4+4]
    require((source,sink)==(0x1a,0x200) and peak>0,'bad path')
    ddr[typ]=(i,avg*1000,peak*1000)
require(ddr[7]==ddr[8] and ddr[7]==(2,0,1171875000),'DDR tables or base units changed')
body=profile['matrix']
routes=[]
for tag in ('gpu_memory','gpu_config','pcie0_memory','usb3_pri_memory'):
    m=body[tag]; nodes=profile['path'](m['source'],m['target'])
    keys={k for _,r in nodes for k in r}
    require(keys==m['resources'].keys(),'route mismatch')
    routes.append({'name':tag,'nodes':m['nodes'],'resources':sorted(keys,key=lambda k:(db[k][3],db[k][0]))})
main=routes[0]
require(main['resources']==['MC0','SH0','ACV'],'GPU associates wrong BCM')
for r in routes[2:]:
    require(set(main['resources'])<set(r['resources']),'do not drop peer constraints')
wmap,amap=profile['wmap'],profile['amap']
mismatch={a:sorted(wmap[a]^amap[a]) for a in sorted(wmap.keys()&amap.keys()) if wmap[a]!=amap[a]}
out={
 'source':'captured elish device tree, live AOP command DB and pinned Windows PEP',
 'linux_host_reference':{'gpu_bin':1,'default_level':initial,'gpu_hz':rate,
   'bus_usecase':ddr[7][0],'average_bytes_s':ddr[7][1],'peak_bytes_s':ddr[7][2]},
 'windows_host_route':['ICBID_MASTER_GFX3D','ICBID_SLAVE_EBI1'],
 'routes':routes,'shared_bcm':main['resources'],
 'nonidentical_same_name_pep_groups':{k:len(v) for k,v in mismatch.items()},
 'deployment_permitted':False,
}
(HERE/'elish-ddr-reference.json').write_text(json.dumps(out,indent=2)+'\n',encoding='ascii')
print(f'PASS: bin 1/default 305 MHz: DDR7 and DDR8 case 2 {ddr[7][2]} B/s peak; routes share MC0/SH0/ACV')
print('Additional same-name membership defects:',out['nonidentical_same_name_pep_groups'])
print('Note: Linux reference demand, never an unqualified Windows BCM value.')
