import sys,collections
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
W={0xc76e0:'CTL-INTF_ACTIVE',0xc7220:'CTL-LAYER-set',0xc74a8:'MERGE3D',0xc78e8:'CTL-CLEAR-ALL',0xc79f0:'CTL-FLUSH',0xc7ad8:'CTL-SWRESET',0xc6c58:'SSPP-cfg',0xc6108:'SSPP-addr',0xc8150:'INTF-timing',0xc8570:'INTF-cfg',0xca6b0:'LM-cfg',0xca098:'tear-check',0x981e8:'TE-off',0x98408:'TE-on'}
srcs={0xac9c0:'ac9c0(init)',0xae0d0:'ae0d0',0xe11a8:'e11a8(stage runner)',0xadff8:'adff8',0xae7c0:'ae7c0',0xae4c0:'ae4c0',0xc5440:'c5440',0xb0018:'b0018',0xad610:'ad610',0xaae70:'aae70',0xae320:'ae320'}
for s,n in srcs.items():
    print('== from',n)
    for w,wn in W.items():
        p=path(s,w)
        if p: print('   ->',wn,'via',' > '.join('%x'%x for x in p))
