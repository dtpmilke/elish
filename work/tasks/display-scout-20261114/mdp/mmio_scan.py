import sys,re,pickle,collections
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
import cfn
idx=cfn.idx
blocks=[(0x1000,0x2000,'TOP'),(0x2000,0x5000,'CTL'),(0x5000,0x25000,'VIG'),(0x25000,0x45000,'DMA'),(0x45000,0x55000,'LM'),(0x55000,0x66000,'DSPP'),(0x66000,0x6b000,'WB'),(0x6b000,0x71000,'INTF'),(0x71000,0x84000,'PP'),(0x84000,0x91000,'M3D/CDM/etc'),(0x91000,0x94000,'DSIx'),(0x94000,0xb0000,'DSI'),(0xb0000,0xc0000,'VBIF')]
def blk(v):
    for lo,hi,n in blocks:
        if lo<=v<hi: return n
res={}
for r in sorted(idx):
    t=cfn.get(r)
    if 'DAT_1401c6fb0' not in t: continue
    consts=set(int(x,16) for x in re.findall(r'\b0x([0-9a-f]{4,6})\b',t))
    cnt=collections.defaultdict(set)
    for v in consts:
        b=blk(v)
        if b: cnt[b].add(v)
    res[r]=cnt
pickle.dump(res,open('mmio_scan.pkl','wb'))
# summary by block
by=collections.defaultdict(list)
for r,c in res.items():
    for b in c: by[b].append(r)
for b in ('TOP','CTL','VIG','DMA','LM','DSPP','WB','INTF','PP','M3D/CDM/etc','VBIF','DSIx'):
    print(b,' '.join('%x'%r for r in sorted(by[b])))
