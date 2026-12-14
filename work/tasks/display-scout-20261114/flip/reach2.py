import sys,collections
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
def path(src,dst):
    prev={src:None}; q=collections.deque([src])
    while q:
        f=q.popleft()
        if f==dst:
            p=[];x=f
            while x is not None: p.append(x); x=prev[x]
            return p[::-1]
        for g in EDGES.get(f,()):
            if g not in prev: prev[g]=f; q.append(g)
    return None
if __name__=='__main__':
    dst=int(sys.argv[1],16)
    tab=[l.split() for l in open('ddi_tab_out.txt')]
    for l in tab:
        t=int(l[0].split('+')[1],16); a=int(l[3],16)
        p=path(a,dst)
        if p: print('tab+%#x %#x ->'%(t,a),' > '.join('%x'%x for x in p))
