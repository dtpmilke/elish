import sys,collections,re
sys.dont_write_bytecode=True
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
EDGES=collections.defaultdict(set)
for a,(m,o,w) in INS.items():
    if m in('bl','b'):
        t=int(o.lstrip('#'),16)
        fa=fstart(a); ft=fstart(t)
        if fa is None or ft is None: continue
        if m=='b' and ft==fa: continue
        if m=='b' and t!=ft: continue
        EDGES[fa].add(ft)
def closure(src,maxd=6):
    seen={src:0};q=collections.deque([src])
    while q:
        f=q.popleft()
        if seen[f]>=maxd: continue
        for g in EDGES.get(f,()):
            if g not in seen: seen[g]=seen[f]+1;q.append(g)
    return seen
def indirect_slots(f):
    end=fend(f) or f+0x1000
    res=[]
    a=f
    last={}
    while a<end:
        if a in INS:
            m,o,w=INS[a]
            mm=re.match(r'(x\d+), \[(x\d+), #(0x[0-9a-f]+)\]$',o) if m=='ldr' else None
            if mm: last[mm.group(1)]=(a,int(mm.group(3),16))
            if m=='blr':
                r=o.strip()
                if r in last: res.append((a,last[r][1]))
        a+=4
    return res
if __name__=='__main__':
    src=int(sys.argv[1],16); d=int(sys.argv[2])
    cl=closure(src,d)
    print('closure size',len(cl))
    slots=collections.defaultdict(list)
    for f,dd in sorted(cl.items(),key=lambda x:x[1]):
        for a,s in indirect_slots(f):
            slots[s].append((f,a))
    for s in sorted(slots):
        if s in (0x590,): continue
        print(hex(s),[ '%x@%x'%x for x in slots[s][:4]])
