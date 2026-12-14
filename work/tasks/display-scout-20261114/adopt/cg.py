import sys,collections,re; sys.path.insert(0,'.')
from pex import *
# function-level edges via bl / b (tail) ; includes only direct edges
EDGES=collections.defaultdict(set)
for a,(m,o,w) in INS.items():
    if m in('bl','b'):
        t=int(o.lstrip('#'),16)
        fa=fstart(a); ft=fstart(t)
        if fa is None or ft is None: continue
        if m=='b' and ft==fa: continue
        if m=='b' and t!=ft: continue   # local branch inside other function? treat only to function start
        EDGES[fa].add(ft)
def path(src,dst,maxd=14):
    prev={src:None}; q=collections.deque([src]); 
    while q:
        f=q.popleft()
        if f==dst:
            p=[];x=f
            while x is not None: p.append(x); x=prev[x]
            return p[::-1]
        for g in EDGES.get(f,()):
            if g not in prev:
                prev[g]=f; q.append(g)
    return None
def reach(src):
    seen={src};q=collections.deque([src])
    while q:
        f=q.popleft()
        for g in EDGES.get(f,()):
            if g not in seen: seen.add(g); q.append(g)
    return seen
