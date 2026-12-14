"""Compare the four GPU S2CB records with the archived INF and Linux SM8250."""
from pathlib import Path
from itertools import combinations
import re, struct, sys
here=Path(__file__).resolve().parent
def require(cond,msg):
    if not cond: raise ValueError(msg)
def check(rows):
    require(len(rows)==4,'record count')
    result={}
    for vm,bank,data in rows:
        entry,sid,mask=struct.unpack('>BHH',data)
        require(entry==255 and bank not in result,'entry/duplicate')
        result[bank]=(vm,sid,mask)
    for i,j in combinations(result,2):
        _,a,x=result[i]
        _,b,y=result[j]
        require((a^b)&~(x|y),f'overlap {i}/{j}')
    require(result=={0:(4,0,0x401),1:(16,2,0x400),2:(4,4,0x400),3:(4,5,0x400)},'different routes')
    return result
inf=here.parent/'clean-install-20261206/driver-backup/qcsmmu8250.inf_arm64_326da5121bfa3145/qcsmmu8250.inf'
rows=[]
for line in inf.read_text(encoding='utf-16').splitlines():
    m=re.match(r'HKR,\s+1\\S2CB\\0x03\\(0x\w+)\\(0x\w+), "MAP", %REG_BINARY%, (.*)',line)
    if m: rows.append((int(m[1],16),int(m[2],16),bytes(int(v,16) for v in m[3].split(','))))
require(len(rows)==8,'expected two INF sets')
ref=check(rows[:4])
require(ref==check(rows[4:]),'INF mismatch')
for invalid in [rows[:3],rows[:3]+[rows[2]],rows[:3]+[(4,3,bytes.fromhex('ff00050401'))]]:
    try:check(invalid)
    except ValueError:continue
    raise ValueError('invalid fixture accepted')
print('PASS two archived INF sets, missing, duplicate and overlapping routes rejected')
if len(sys.argv)>1:
    actual=[]
    for line in Path(sys.argv[1]).read_text(encoding='utf-8-sig').splitlines():
        if ' MAP=' not in line:continue
        pair,raw=line.split(' MAP=')
        vm,bank=pair.split('\\')
        actual.append((int(vm,16),int(bank,16),bytes.fromhex(raw.replace('-',''))))
    live=check(actual)
    require(live==ref,'live mismatch')
    context=(here/'mmu-live.log').read_text(encoding='utf-8-sig')
    maps=re.findall(r'\\0060\\1\\CTXI MAP=([A-Fa-f0-9-]+)$',context,re.M)
    require(len(maps)==1,'expected one MMU1 CTXI record')
    triples=list(struct.iter_unpack('BBB',bytes.fromhex(maps[0].replace('-',''))))
    require(sorted(triples)==sorted((3,k,v[0]) for k,v in live.items()),'CTXI mismatch')
    header=(here/'src/a650_gmu_domain.h').read_text()
    def compare_driver(source):
        def value(name):
            values=re.findall(r'^#define ELISH_GMU_KERNEL_'+name+r'\s+(\d+)u$',source,re.M)
            require(len(values)==1,'missing or duplicate '+name)
            return int(values[0])
        require(value('CB')==3 and value('SID')==live[3][1],'driver route mismatch')
    compare_driver(header)
    for name in ['CB','SID']:
        bad=re.sub(r'(ELISH_GMU_KERNEL_'+name+r'\s+)\d+u',r'\g<1>0u',header)
        try:compare_driver(bad)
        except ValueError:continue
        raise ValueError('wrong driver '+name+' accepted')
    claimed=set()
    for bank,(vm,sid,mask) in sorted(live.items()):
        ids={x for x in range(65536) if x & ~mask == sid & ~mask}
        require(ids.isdisjoint(claimed),'overlap in exhaustive check')
        claimed.update(ids)
        if bank==3:require(ids=={5,0x405},'GMU aliases')
        print(f'PASS live CB{bank} VM={vm:#x} SID={sid} MASK={mask:#x} matches={sorted(map(hex,ids))}')
    print('PASS CTXI, driver CB/SID, two negative fixtures, disjoint 16-bit sets')
